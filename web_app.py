"""Local-only driver monitoring dashboard. Run python web_app.py."""
import runtime_config
import argparse
import atexit
import json
import math
from pathlib import Path
import secrets
import threading
import time
import webbrowser
import traceback
from camera_io import open_camera, named_cameras
from phone_link import PhoneLink
from emergency_cues import EmergencyCues
from crash_detection import CrashFusion, CrashVision, motion_ready
from face_registry import FaceRegistry
from session_log import MinuteLog, IST
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from engine import Engine
from risk import Risk
from seatbelt import driver_torso_region
from seatbelt_classifier import SeatbeltMonitor
from advanced import Advanced, BlackBox, landmarks_cues, FEATURES, ALERTS
from fire_smoke_model import SceneMonitor, merge_scene_alerts, MODEL_PATH as FIRE_MODEL_PATH, CUSTOM_MODEL_PATH
from earbuds import EarbudMonitor, ear_regions
from behaviour_model import BehaviourMonitor, MODEL_PATH, verified
from gestures import GestureTracker
from driving import DrivingRules, signals_from_landmarks, validate_wheel
from dataclasses import asdict
from contextlib import ExitStack
from collections import deque, Counter
from types import SimpleNamespace
from secondary_worker import SecondaryWorker
from latest_capture import LatestCapture
from preview_worker import PreviewWorker
from fps_governor import FpsGovernor, MIN_TARGET_FPS, MAX_TARGET_FPS
from aux_process import ProcessSecondaryWorker
from cpu_layout import isolate_main, restore
from performance_log import append_performance_sample

ROOT=Path(__file__).resolve().parent
TOKEN=secrets.token_urlsafe(24)
BUILD='T3-02-THIRD-EYE-R24-RELAY-HAZARDS'

def collect_action_alerts(behaviour, objects, raised_hands=0, near_chest=False, both_earbuds=False):
    alerts=list(behaviour['alerts'])
    if both_earbuds:
        alerts.append({'code':'BOTH_EARBUDS','severity':'WARNING','priority':130,
                       'message':"Don't wear AirPods during driving.",
                       'seconds':0,'object_only':True})
    if raised_hands==1:
        alerts.append({'code':'ONE_HAND_RAISED','severity':'WARNING','priority':120,'message':'One hand is raised. Keep both hands in a safe driving position.','seconds':0,'object_only':True})
    if raised_hands>=2:
        alerts.append({'code':'HANDS_RAISED','severity':'CRITICAL','priority':145,'message':'Both hands raised. Lower your hands.','seconds':0,'object_only':True})
    if any(item['label']=='cell phone' for item in objects):
        alerts=[a for a in alerts if a['code']!='PHONE_USE']
        alerts.append({'code':'PHONE_USE','severity':'CRITICAL','priority':150,
                       'message':'Cell phone detected. Keep your attention on driving.',
                       'seconds':0,'object_only':True})
    return alerts


def observed_actions(data, raised_hands, behaviour=None):
    if data['stage'] in ('CALIBRATING','UNAVAILABLE'):
        return []
    signals=data['signals']
    actions=[]
    if raised_hands:
        actions.append('One hand raised' if raised_hands==1 else 'Both hands raised')
    if signals['head_away']:
        actions.append('Looking away')
    if data['closed_seconds']>=0.25:
        actions.append('Eyes closed')
    if data['yawn_seconds']>=1:
        actions.append('Mouth open')
    if signals['face_hands']:
        actions.append('Both hands near face' if signals['face_hands']==2 else 'One hand near face')
    for key,label in [('near_chest','Hand near chest'),('near_mouth','Hand near mouth'),('bottle_mouth','Possible drinking')]:
        if signals[key]:
            actions.append(label)
    if signals['phone']:
        actions.append('Phone near ear' if signals['phone_ear'] else 'Possible phone use')
    if behaviour:
        codes={a.get('code') for a in behaviour.get('alerts',[])}
        if 'ONE_HAND_AWAY' in codes:actions.append('One hand away from wheel')
        if 'BOTH_HANDS_AWAY' in codes:actions.append('Both hands away from wheel')
    return actions


def fatigue_score_alert(score):
    """Return an estimated fatigue alert band; values are project heuristics."""
    if not isinstance(score,(int,float)) or not math.isfinite(float(score)):return None
    score=max(0,min(100,float(score)))
    if score>=85:return {'code':'FATIGUE_SCORE','severity':'CRITICAL','priority':115,'message':f'Critical fatigue score: {int(score)}/100. Stop safely and rest.','seconds':0}
    if score>=65:return {'code':'FATIGUE_SCORE','severity':'WARNING','priority':96,'message':f'High fatigue score: {int(score)}/100. Take a safe rest break.','seconds':0}
    if score>=35:return {'code':'FATIGUE_SCORE','severity':'ADVISORY','priority':56,'message':f'Elevated fatigue score: {int(score)}/100. Consider a rest break.','seconds':0}
    return None


class ActivityCounts:
    def __init__(self):
        self.recent=deque()
        self.totals=Counter()
        self.actions=set()
        self.closed_at=None
        self.previous_at=None
        self.was_open=False

    def update(self, elapsed, actions, eye_closed):
        for action in sorted(set(actions)-self.actions):
            self.record(elapsed,action)
        self.actions=set(actions)
        if eye_closed is None or (self.previous_at is not None and elapsed-self.previous_at>.25):
            self.closed_at=None
            self.was_open=False
        if eye_closed is True and self.was_open:
            self.closed_at=elapsed
            self.was_open=False
        if eye_closed is False:
            if self.closed_at is not None and .05<=elapsed-self.closed_at<=.5:
                self.record(elapsed,'Blink')
            self.closed_at=None
            self.was_open=True
        self.previous_at=elapsed
        while self.recent and self.recent[0][0]<=elapsed-60:
            self.recent.popleft()
        return dict(Counter(action for _,action in self.recent))

    def record(self, elapsed, action):
        self.recent.append((elapsed,action))
        self.totals[action]+=1


class Monitor:
    def __init__(self):
        self.lock=threading.RLock()
        self.camera_lock=threading.Lock()
        self.camera_index=None
        self.camera_backends={}
        self.camera_devices={}
        self.phone=PhoneLink()
        self.faces=FaceRegistry(ROOT)
        self.auto_sos=False
        self.auto_owner_alerts=False



        self.chest_sent=False
        self.emergency_cues=EmergencyCues()
        self.crash=CrashFusion()

        self.minute_log=None
        self.activity_log=[]
        self.last_activity=None
        self.activity_counts=ActivityCounts()
        self.engine=Engine()
        self.tier_risk=Risk()
        self.advanced=Advanced()
        self.blackbox=BlackBox(ROOT/'data'/'blackbox.sqlite3')
        self.gestures=GestureTracker()
        self.driving=DrivingRules()
        self.wheel=None
        self.thread=None
        self.stop_event=threading.Event()
        self.jpeg=None
        self.data={'stage':'STOPPED','message':'Press Start monitoring','fps':0,'inference_ms':0}
        self.started=time.monotonic()

    def available_cameras(self):
        import cv2
        with self.camera_lock:
            with self.lock:
                if self.thread and self.thread.is_alive():
                    return None
            devices = named_cameras(cv2)
            self.camera_devices = {d['id']: d for d in devices}
            if devices:
                return [d['id'] for d in devices]
            cameras=[]
            for index in range(9):
                try:
                    capture, _, backend = open_camera(cv2, index, attempts=2, configure=False)
                except RuntimeError:
                    continue
                capture.release()
                self.camera_backends[index]=backend
                cameras.append(index)
                self.camera_devices[index] = {'id': index, 'index': index, 'backend': backend, 'name': f'Camera {index}', 'named': False}
            return cameras

    def start(self,camera=0):
        with self.camera_lock, self.lock:
            if self.thread and self.thread.is_alive(): return
            self.camera_index=camera
            self.activity_log=[]
            self.last_activity=None
            self.activity_counts=ActivityCounts()
            self.minute_log=MinuteLog(ROOT/'records')
            self.chest_sent=False
            self.emergency_cues.reset()
            self.crash.reset()



            self.engine.reset()
            self.tier_risk.reset()
            self.advanced.reset()
            self.blackbox.start()
            self.gestures=GestureTracker()
            self.driving.reset()
            self.wheel=None
            self.started=time.monotonic()
            self.frame_at=self.started
            self.jpeg_at=self.started
            self.engine.calibrate()
            self.stop_event.clear()
            self.jpeg=None
            self.data={'stage':'STARTING','message':'Opening local webcam','fps':0,'inference_ms':0}
            self.thread=threading.Thread(target=self.run,args=(camera,),daemon=True)
            self.thread.start()

    def stop(self):
        self.stop_event.set()
        with self.lock:self.crash.reset()
        worker=self.thread
        if worker: worker.join(timeout=5)
        with self.lock:
            if worker and not worker.is_alive():
                try:
                    reports=ROOT/'reports'; reports.mkdir(exist_ok=True)
                    name=time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+'.json'
                    (reports/name).write_text(json.dumps(self.report(),indent=2),encoding='utf-8')
                except Exception as exc: print('Could not save session report:',exc,flush=True)
            if worker and worker.is_alive():
                self.data.update(stage='STOPPING',message='Waiting for camera to release')
            else:
                self.jpeg=None
                self.data={'stage':'STOPPED','message':'Camera stopped','fps':0,'score':None}

    def record_activity(self,elapsed,data):
        actions=tuple(data['observed_actions'])
        alerts=tuple(alert['message'] for alert in data['active_alerts'])
        current=(data['stage'],actions,alerts)
        if current!=self.last_activity:
            self.activity_log.append({
                'seconds':round(elapsed,2),'timestamp_ist':data.get('ist_time') or datetime.now(IST).isoformat(timespec='seconds'),'stage':current[0],
                'actions':list(actions),'alerts':list(alerts),
                'attention_risk':data.get('driver_risk',data.get('score')),
            })
            self.last_activity=current

    def report(self):
        blackbox=self.blackbox.events()
        with self.lock:
            return {'prototype':True,'session':self.snapshot(),'activity_log':list(self.activity_log),
                    'action_totals':dict(self.activity_counts.totals), 'yawn_total':self.engine.yawn_total,
                    'blackbox':blackbox, 'note':'Camera-based estimates. Critical event telemetry saved locally; no video is saved.'}

    def snapshot(self):
        with self.lock:
            result=dict(self.data)
            result['build']=BUILD
            current=datetime.now(IST)
            result['ist_time']=current.isoformat(timespec='seconds')
            result['night_mode']=current.hour>=20 or current.hour<6
            result['phone_link']=self.phone.snapshot()
            result['crash']=self.crash.snapshot(time.monotonic())
            result['crash']['motion_ready']=motion_ready(result['phone_link']['motion'],time.monotonic())
            result['face_identity']=self.faces.snapshot()
            result['auto_sos_enabled']=self.auto_sos
            result['auto_owner_alerts_enabled']=self.auto_owner_alerts
            result['settings']=vars(self.engine.settings).copy()
            result['events']=list(self.engine.events)
            result['wheel_area']=self.wheel
            result['activity_count']=len(self.activity_log)
            result['camera_index']=self.camera_index
            result['camera_name']=self.camera_devices.get(self.camera_index, {}).get('name')
            result['running']=bool(self.thread and self.thread.is_alive())
            result['frame_age_seconds']=round(time.monotonic()-self.frame_at,2) if hasattr(self,'frame_at') else None
            result['preview_age_seconds']=round(time.monotonic()-self.jpeg_at,2) if self.jpeg is not None and hasattr(self,'jpeg_at') else None
            return result

    def run(self,camera):
        cap=None; reader=None; layout={}
        try:
            import cv2
            device = self.camera_devices.get(camera, {})
            cap, first_frame, backend = open_camera(cv2, device.get('index', camera), stopped=self.stop_event.is_set, preferred=device.get('backend', self.camera_backends.get(camera)), strict=bool(device.get('named')))
            if self.stop_event.is_set(): return
            reader=LatestCapture(cap,first_frame)
            # Publish a real preview before importing or initializing AI models.
            success, encoded = cv2.imencode('.jpg', cv2.flip(first_frame,1))
            with self.lock:
                self.data.update(message='Camera connected; loading AI models', camera_backend=backend)
                if success:
                    self.jpeg=encoded.tobytes()
                    self.frame_at=time.monotonic()
                    self.jpeg_at=self.frame_at
            layout=isolate_main()
            cv2.setNumThreads(1)
            import mediapipe as mp
            import numpy as np
            model=ROOT/'models'/'face_landmarker.task'
            if not model.is_file(): raise RuntimeError('Model missing. Run SETUP_WINDOWS.cmd first.')
            opts=mp.tasks.vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
                running_mode=mp.tasks.vision.RunningMode.VIDEO,num_faces=1,
                output_face_blendshapes=True,output_facial_transformation_matrixes=True)
            gamma_lut=np.array([((i/255)**.65)*255 for i in range(256)],dtype=np.uint8)
            clahe=cv2.createCLAHE(clipLimit=2.0,tileGridSize=(8,8))
            prev=time.monotonic(); timestamp=-1; fps=0
            loop_times=deque(maxlen=180);last_profile=0;profile_file=None
            fps_governor=FpsGovernor(time.monotonic())
            fps_profile=fps_governor.profile
            def encode_preview(image):
                preview_image=image
                if preview_image.shape[1]>fps_profile.preview_width:
                    preview_height=round(preview_image.shape[0]*fps_profile.preview_width/preview_image.shape[1])
                    preview_image=cv2.resize(preview_image,(fps_profile.preview_width,preview_height),interpolation=cv2.INTER_AREA)
                ok,encoded=cv2.imencode('.jpg',preview_image,[cv2.IMWRITE_JPEG_QUALITY,fps_profile.preview_quality])
                return encoded.tobytes() if ok else None
            def publish_preview(jpeg,at):
                if self.stop_event.is_set():return
                with self.lock:
                    if at<getattr(self,'jpeg_at',0):return
                    self.jpeg=jpeg;self.jpeg_at=at
                self.faces.process_async(jpeg)
            with ExitStack() as stack:
                preview=stack.enter_context(PreviewWorker(encode_preview,publish_preview))
                earbuds=stack.enter_context(EarbudMonitor())
                detector=stack.enter_context(mp.tasks.vision.FaceLandmarker.create_from_options(opts))
                aux=stack.enter_context(ProcessSecondaryWorker(ROOT,layout.get('aux',[])))
                custom=stack.enter_context(BehaviourMonitor())
                belt_monitor=stack.enter_context(SeatbeltMonitor())
                scene_monitor=stack.enter_context(SceneMonitor())
                crash_vision=CrashVision()
                while not self.stop_event.is_set():
                    loop_begin=time.monotonic()
                    frame,captured_at,capture_sequence,dropped_frames,camera_read_ms=reader.read()
                    if self.stop_event.is_set():break
                    capture_ms=(time.monotonic()-loop_begin)*1000
                    preprocess_start=time.monotonic()
                    frame=cv2.flip(frame,1)
                    if frame.shape[1]>640:
                        frame=cv2.resize(frame,(640,round(frame.shape[0]*640/frame.shape[1])),interpolation=cv2.INTER_AREA)
                    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
                    brightness=float(gray.mean())
                    visual_crash=crash_vision.update(gray,captured_at)
                    self.phone.poll_motion(time.monotonic())
                    with self.lock: gamma=self.engine.settings.gamma
                    image=cv2.LUT(frame,gamma_lut) if gamma and brightness<65 else frame
                    if gamma and brightness<65:
                        lab=cv2.cvtColor(image,cv2.COLOR_BGR2LAB);lab[:,:,0]=clahe.apply(lab[:,:,0]);image=cv2.cvtColor(lab,cv2.COLOR_LAB2BGR)
                    rgb=np.ascontiguousarray(cv2.cvtColor(image,cv2.COLOR_BGR2RGB))
                    now=captured_at; elapsed=now-self.started
                    timestamp=max(timestamp+1,int(elapsed*1000))
                    before=time.monotonic()
                    # Adaptive face-input scaling protects the primary face-analysis loop.
                    # All geometric outputs are normalized, so downstream measurements
                    # continue using the original 640px frame dimensions.
                    face_rgb=rgb
                    if face_rgb.shape[1]>fps_profile.face_width:
                        face_height=round(face_rgb.shape[0]*fps_profile.face_width/face_rgb.shape[1])
                        face_rgb=cv2.resize(face_rgb,(fps_profile.face_width,face_height),interpolation=cv2.INTER_AREA)
                    mp_image=mp.Image(image_format=mp.ImageFormat.SRGB,data=face_rgb)
                    preprocess_ms=(time.monotonic()-preprocess_start)*1000
                    face_start=time.monotonic()
                    result=detector.detect_for_video(mp_image,timestamp)
                    face_ms=(time.monotonic()-face_start)*1000
                    hands,torso,object_boxes,aux_times,aux_error=aux.update(time.monotonic(),rgb,timestamp,performance_level=fps_profile.level)
                    fresh_objects=list(object_boxes) if object_boxes is not None else []
                    custom.submit_interval=fps_profile.behaviour_interval
                    custom.max_age=max(1.0,fps_profile.behaviour_interval*1.5)
                    belt_region=driver_torso_region(result.face_landmarks,torso.pose_landmarks,frame.shape[1],frame.shape[0])
                    custom_boxes,custom_fresh=custom.update(time.monotonic(),frame,None if belt_monitor.installed else belt_region)
                    fresh_objects+=custom_boxes
                    belt_state,belt_status,belt_direction,belt_ready=belt_monitor.update(time.monotonic(),frame,belt_region)
                    blur=float(cv2.Laplacian(gray,cv2.CV_64F).var())
                    gesture=self.gestures.update(elapsed,hands.hand_landmarks if brightness>=25 else [],torso.pose_landmarks if brightness>=25 else [],result.face_landmarks if brightness>=25 else [],frame.shape[1],frame.shape[0])
                    inference=(time.monotonic()-before)*1000
                    quality='FACE NOT VISIBLE - check camera or obstruction'
                    ear=mar=pose=None
                    if result.face_landmarks and result.facial_transformation_matrixes:
                        pts=result.face_landmarks[0]; h,w=frame.shape[:2]
                        def dist(i,j): return math.hypot((pts[i].x-pts[j].x)*w,(pts[i].y-pts[j].y)*h)
                        def ratio(indices):
                            a,b,c,d,e,f=indices
                            return (dist(b,f)+dist(c,e))/(2*max(dist(a,d),1e-6))
                        ear=(ratio((33,160,158,133,153,144))+ratio((362,385,387,263,373,380)))/2
                        mar=(dist(13,14)+dist(82,87)+dist(312,317))/(3*max(dist(78,308),1e-6))
                        matrix=np.array(result.facial_transformation_matrixes[0])[:3,:3]
                        u,_,v=np.linalg.svd(matrix); rotation=u@v
                        # XYZ Euler extraction; angles used relative to neutral calibration.
                        pitch=math.degrees(math.atan2(rotation[2,1],rotation[2,2]))
                        yaw=math.degrees(math.atan2(-rotation[2,0],math.hypot(rotation[0,0],rotation[1,0])))
                        roll=math.degrees(math.atan2(rotation[1,0],rotation[0,0]))
                        pose=(yaw,pitch,roll)
                        quality='TRACKED'
                        xs=[p.x for p in pts]; ys=[p.y for p in pts]
                        if min(xs)<0 or max(xs)>1 or min(ys)<0 or max(ys)>1: quality='FACE PARTLY OUTSIDE FRAME'
                        if brightness<25: quality='TOO DARK - add light; eye state uncertain'
                        if result.face_blendshapes:
                            blends={b.category_name:b.score for b in result.face_blendshapes[0]}
                            blink=max(blends.get('eyeBlinkLeft',0),blends.get('eyeBlinkRight',0))
                            with self.lock: threshold=self.engine.settings.ear_threshold
                            # Conservative disagreement flag, not a reliable sunglasses detector.
                            if ear<threshold*.75 and blink<.15: quality='EYE STATE UNCERTAIN - check obstruction / glasses'
                    if blur<18: quality='IMAGE TOO BLURRY - monitoring uncertain'
                    regions=ear_regions(result.face_landmarks[0],frame.shape) if result.face_landmarks and brightness>=25 and blur>=18 else None
                    earbuds.submit_interval=fps_profile.earbud_interval
                    both_earbuds=earbuds.update(time.monotonic(),rgb,regions, frontal=bool(pose and abs(pose[0])<18))
                    raised_hands=0
                    if torso.pose_landmarks:
                        shoulders=[torso.pose_landmarks[0][index] for index in (11,12)]
                        if all(shoulder.visibility>=.65 for shoulder in shoulders):
                            shoulder_height=sum(shoulder.y for shoulder in shoulders)/2
                            raised_hands=sum(
                                sum(hand[index].y for index in (0,5,9,13,17))/5 < shoulder_height-.04
                                for hand in hands.hand_landmarks
                            )
                    scene=scene_monitor.update(time.monotonic(),frame)
                    with self.lock:
                        raw_pose=pose
                        tier=self.tier_risk.update(elapsed,ear if quality=='TRACKED' else None,mar if quality=='TRACKED' else None,raw_pose if quality=='TRACKED' else None,moving=True)
                        if pose and self.engine.baseline and not self.engine.calibrating:
                            pose=tuple((v-b+180)%360-180 for v,b in zip(pose,self.engine.baseline[1:]))
                        data=self.engine.update(elapsed,ear,mar,pose,quality)
                        data['tier_a']=tier
                        data['runtime']={'earbud_device':earbuds.device,'earbud_backend':getattr(earbuds.model,'backend',None),'behaviour_backend':getattr(custom.model,'backend',None),'behaviour_device':custom.device,'opencv_threads':cv2.getNumThreads(),'aux_error':aux_error,'aux_backend':'spawn-process-shared-memory','cpu_layout':layout,'aux_process':aux.last.get('_runtime'),'capture':reader.metrics(),'earbud_inference_ms':earbuds.inference_ms,'behaviour_inference_ms':custom.inference_ms,'note':'YOLO timings are worker wall time; face stays on MediaPipe CPU'}
                        data['calibration_reason']=('Complete' if not self.engine.calibrating else quality if quality!='TRACKED' else 'Keep eyes open' if ear is not None and ear<.15 else 'Relax mouth' if mar is not None and mar>=self.engine.settings.mar_threshold else 'Face camera' if pose and max(abs(v) for v in pose)>=35 else 'Collecting valid open-eye baseline')
                        data['gesture']=gesture
                        wheel=self.wheel
                        signal=signals_from_landmarks(hands.hand_landmarks,torso.pose_landmarks,result.face_landmarks,pose,quality,self.engine.calibrating,self.wheel,fresh_objects,frame.shape[1],frame.shape[0])
                        signal.head_away=bool(pose and (abs(pose[0])>self.engine.settings.head_degrees or abs(pose[1])>self.engine.settings.head_degrees))
                        behaviour=self.driving.update(elapsed,signal)
                        base_stage=data['stage']
                        base_message=data['message']
                        data['active_alerts']=collect_action_alerts(behaviour,fresh_objects,raised_hands,gesture['kind']=='CHEST',both_earbuds)
                        if base_stage in ('WARNING','EMERGENCY_DEMO','ADVISORY'):
                            data['active_alerts'].append({'code':'FACE_'+base_stage,'severity':'CRITICAL' if base_stage=='EMERGENCY_DEMO' else base_stage,'priority':110 if base_stage=='EMERGENCY_DEMO' else 82 if base_stage=='WARNING' else 70 if base_message.startswith('Sustained mouth') else 40,'message':base_message,'seconds':data['closed_seconds']})
                        data['signals']=asdict(signal)
                        data['observed_actions']=observed_actions(data,raised_hands,behaviour)
                        data['earbud_status']=earbuds.status
                        if both_earbuds:
                            data['observed_actions'].append('Earbud detected')
                        action_labels=set(data['observed_actions'])
                        if any(obj['label']=='cell phone' for obj in fresh_objects):
                            action_labels.add('Cell phone detected')
                        eye_closed=ear<self.engine.settings.ear_threshold if quality=='TRACKED' and ear is not None and not self.engine.calibrating else None
                        data['yawn_total']=self.engine.yawn_total
                        data['ist_time']=datetime.now(IST).isoformat(timespec='seconds')
                        chest_observed=(gesture['chest_available'] and bool(hands.hand_landmarks) and brightness>=25 and blur>=18 and not self.engine.calibrating and time.monotonic()-aux.last_at['hands']<=1.0 and time.monotonic()-aux.last_at['body']<=1.2)
                        chest_held=gesture['kind']=='CHEST' if chest_observed else None
                        if not chest_held:self.chest_sent=False
                        data['chest_phase']=('EMERGENCY' if gesture['seconds']>=10 else 'WARNING' if gesture['seconds']>=5 else 'OBSERVING') if chest_held else 'CLEAR'
                        data['face_quality']=quality
                        cues=landmarks_cues(result.face_landmarks,hands.hand_landmarks,torso.pose_landmarks,fresh_objects,frame.shape[1],frame.shape[0],custom_fresh=custom_fresh)
                        cues['visual_smoke']=scene['smoke']
                        if belt_monitor.installed:
                            cues['seatbelt']=belt_state
                            cues['seatbelt_status']=belt_status
                            cues['seatbelt_custom_ready']=belt_ready
                        data['advanced'],extra=self.advanced.update(elapsed,data,cues,brightness,blur,signal,custom_fresh)
                        extra=merge_scene_alerts(extra,scene)
                        data['scene_hazards']=scene
                        data['advanced']['seatbelt_model_installed']=belt_monitor.installed
                        data['advanced']['seatbelt_model_ready']=belt_ready
                        data['advanced']['seatbelt_direction']=belt_direction if data['advanced']['seatbelt_fastened'] is True else None
                        data['advanced']['custom_model_error']=custom.error
                        data['advanced']['custom_model_status']=custom.status
                        # Count all explicit secondary-model events once per observed episode.
                        event_labels={'GAZE_AWAY':'Looking away','SLOW_BLINK':'Slow blink','HEAD_NOD':'Possible head nod','EYE_RUB':'Eye rubbing','EATING':'Possible eating','SMOKING':'Possible smoking / smoke','FIRE_HAZARD':'Possible fire','SEATBELT':'Seat belt warning','POSTURE':'Posture change','CONVERSATION':'Head turned with mouth movement','SLUMP':'Driver slump','CAMERA_QUALITY':'Camera quality warning','FATIGUE_TREND':'Fatigue trend warning','RECOVERY_PENDING':'Recovery pending'}
                        for alert in extra:
                            label=event_labels.get(alert.get('code'))
                            if label and label not in data['observed_actions']:data['observed_actions'].append(label)
                        # Add model-confirmed events to the session counter only when their state is observed.
                        if data['advanced'].get('slump') is True and 'Driver slump' not in data['observed_actions']:
                            data['observed_actions'].append('Driver slump')
                        if isinstance(data['advanced'].get('fatigue_score'),(int,float)) and data['advanced']['fatigue_score']>=35 and 'Fatigue score elevated' not in data['observed_actions']:
                            data['observed_actions'].append('Fatigue score elevated')
                        if data.get('closed_seconds',0)>=2.0 and 'Long time eye closing' not in data['observed_actions']:
                            data['observed_actions'].append('Long time eye closing')
                        counts=self.activity_counts.update(elapsed,set(data['observed_actions']),eye_closed)
                        data['counts_60s']=counts
                        data['blink_total']=self.activity_counts.totals.get('Blink',0)
                        data['active_alerts'].extend(extra)
                        # Fatigue warnings are driven by the estimated 0–100 fatigue score.
                        fatigue_score=data['advanced'].get('fatigue_score')
                        score_alert=fatigue_score_alert(fatigue_score)
                        if score_alert:data['active_alerts'].append(score_alert)
                        # A sustained, visible chest gesture (10s) requests one emergency per incident, only when armed.
                        # Forward slump remains a local alert only.
                        slump_active=(data['advanced'].get('slump') if brightness>=25 and blur>=18
                                      and not self.engine.calibrating and time.monotonic()-aux.last_at['body']<=1.2 else None)
                        if chest_held and gesture['seconds']>=5:
                            data['active_alerts']=[a for a in data['active_alerts'] if a['code']!='CHEST']
                            urgent=gesture['seconds']>=10
                            data['active_alerts'].append({'code':'CHEST','severity':'CRITICAL' if urgent else 'WARNING','priority':160 if urgent else 100,'message':'Possible distress: hand near chest. Pull over safely if unwell.','seconds':gesture['seconds'],'object_only':True})
                        if slump_active:
                            data['active_alerts']=[a for a in data['active_alerts'] if a['code']!='SLUMP']
                            data['active_alerts'].append({'code':'SLUMP','severity':'CRITICAL','priority':170,'message':'Possible forward slump. Stop safely if unwell.','seconds':0,'object_only':True})
                        due=self.emergency_cues.update(elapsed,chest_held,slump_active,self.auto_sos)
                        if due:
                            reason='Possible driver distress: hand held near chest for 10 seconds.'
                            sent=self.phone.send(reason,call=True)
                            data['collapse_escalation']='Emergency SMS/call queued; check paired phone result' if sent else 'Emergency relay unavailable; not sent'
                        data['slump_seconds']=0  # No remote slump escalation timer.
                        if tier['stage'] in ('WARNING','CRITICAL HAZARD') and not tier['occluded']:
                            eye_alert=bool(data.get('closed_seconds',0)>=2.0)
                            data['active_alerts'].append({'code':'EYES_CLOSED' if eye_alert else 'FATIGUE','severity':'CRITICAL' if tier['stage']=='CRITICAL HAZARD' else 'WARNING','priority':132 if eye_alert else 95,'message':'Long time eye closing: open your eyes' if eye_alert else tier['message'],'seconds':tier['closed_seconds']})
                        if tier['occluded']:
                            data['active_alerts'].append({'code':'CAMERA_QUALITY','severity':'WARNING','priority':85,'message':'DRIVER NOT DETECTED / CAMERA BLOCKED','seconds':tier['lost_seconds'],'object_only':True})
                        now_crash=time.monotonic()
                        link=self.phone.snapshot()
                        if not self.stop_event.is_set():
                            crash_due=self.crash.update(now_crash,visual_crash and now_crash-captured_at<.8,
                                link['motion'],link['status']=='Connected' and link['emergency_ready'] and now_crash-captured_at<1.5)
                            if crash_due:
                                sent=self.phone.send('Possible collision: camera movement and mounted phone impact detected. Please check driver.',call=True)
                                self.crash.complete(sent)
                        crash=self.crash.snapshot(now_crash)
                        if crash['state']=='COUNTDOWN':
                            data['active_alerts'].append({'code':'CRASH_SOS','severity':'CRITICAL','priority':185,'message':'Possible collision. Emergency request in '+str(crash['seconds'])+'s — cancel if safe.','seconds':0,'object_only':True})
                        elif crash['state']=='POSSIBLE CRASH - LOCAL ONLY':
                            data['active_alerts'].append({'code':'CRASH_SOS','severity':'CRITICAL','priority':185,'message':'Possible collision. Local warning only; crash SOS not armed.','seconds':0,'object_only':True})
                        elif crash['state']=='CAMERA MOVEMENT':
                            data['active_alerts'].append({'code':'CRASH_SOS','severity':'ADVISORY','priority':60,'message':'Abrupt camera movement; no confirmed crash.','seconds':0,'object_only':True})
                        data['active_alerts'].sort(key=lambda a:a['priority'],reverse=True)
                        data['driver_risk']=tier['score']
                        data['driving']=behaviour
                        data['objects']=fresh_objects
                        data['object_detection']=('Ready - phone, drink and food model loaded' if object_boxes is not None else 'Phone detector awaiting fresh result') if not aux_error else 'Phone/hand detector error: '+aux_error
                        data['face_quality']=quality
                        if data['active_alerts'] and data['stage'] not in ('EMERGENCY_DEMO','CALIBRATING','UNAVAILABLE'):
                            top=data['active_alerts'][0]
                            data['stage']='CRITICAL' if top['severity']=='CRITICAL' else 'WARNING' if top['severity']=='WARNING' else 'ADVISORY'
                            data['message']=top['message']
                        for alert in behaviour['new_alerts']:
                            self.engine.events.appendleft({'seconds':round(elapsed,2),'stage':alert['severity'],'message':alert['message'],'code':alert['code']})
                        self.record_activity(elapsed,data)
                    persist_start=time.monotonic()
                    try:
                        if self.minute_log:self.minute_log.update(data)
                    except Exception as exc:data['record_error']=str(exc)
                    try:self.blackbox.record(elapsed,data)
                    except Exception as exc:data['blackbox_error']=str(exc)
                    persist_ms=(time.monotonic()-persist_start)*1000
                    # JPEG runs independently; retain only the latest pending image.
                    preview.submit(image,captured_at)
                    preview_metrics=preview.metrics()
                    # Do not process faster than the 38 FPS ceiling on high-rate cameras.
                    work_seconds=time.monotonic()-loop_begin
                    delay=FpsGovernor.frame_delay(work_seconds)
                    if delay>0:self.stop_event.wait(delay)
                    end=time.monotonic();jpeg_ms=preview_metrics['jpeg_ms']
                    data['runtime']['preview']=preview_metrics
                    loop_times.append(end)
                    while loop_times and end-loop_times[0]>5:loop_times.popleft()
                    fps=(len(loop_times)-1)/(loop_times[-1]-loop_times[0]) if len(loop_times)>1 and loop_times[-1]>loop_times[0] else 0
                    fps_profile=fps_governor.update(fps,end)
                    fps_status=fps_governor.status(fps)
                    timing={'capture_ms':round(capture_ms,1),'camera_read_ms':round(camera_read_ms,1),'frame_age_ms':round((end-captured_at)*1000,1),'persist_ms':round(persist_ms,1),'preprocess_ms':round(preprocess_ms,1),'face_ms':round(face_ms,1),'jpeg_ms':round(jpeg_ms,1),'loop_ms':round((end-loop_begin)*1000,1),'fps_target_min':MIN_TARGET_FPS,'fps_target_max':MAX_TARGET_FPS,'fps_mode':fps_profile.level,'fps_status':fps_status,**{f'aux_{k}_ms':v for k,v in aux_times.items()}}
                    if end-last_profile>=5:
                        last_profile=end
                        try:
                            directory=ROOT/'performance';directory.mkdir(exist_ok=True)
                            if profile_file is None:profile_file=directory/(time.strftime('%Y%m%d-%H%M%S')+'-performance.csv')
                            profile_file=append_performance_sample(profile_file,elapsed,fps,timing)
                        except Exception as error:
                            # Performance logging is diagnostic only. A CSV schema
                            # mismatch or disk issue must never terminate camera analysis.
                            timing['log_error']=f'{type(error).__name__}: {error}'

                    with self.lock:
                        data.update(fps=round(fps,1),fps_target={'min':MIN_TARGET_FPS,'max':MAX_TARGET_FPS},fps_governor_target=fps_governor.target_fps,fps_status=fps_status,fps_mode=fps_profile.level,fps_face_input_width=fps_profile.face_width,inference_ms=round(face_ms,1),performance=timing,brightness=round(brightness),low_light=brightness<65)
                        self.data=data
                        self.frame_at=captured_at
                        data['capture_sequence']=capture_sequence
                        data['dropped_capture_frames']=dropped_frames
        except Exception as exc:
            traceback.print_exc()
            with self.lock:
                self.jpeg=None
                self.data={'stage':'ERROR','message':f'{type(exc).__name__}: {exc}','fps':0,'inference_ms':0,'score':None}
        finally:
            with self.lock:self.crash.reset()
            if reader is not None:reader.close()
            elif cap is not None:cap.release()
            restore(layout)

monitor=Monitor()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,code,body,kind='application/json',etag=None):
        if isinstance(body,(dict,list)): body=json.dumps(body,allow_nan=False).encode()
        if isinstance(body,str): body=body.encode()
        self.send_response(code)
        if etag:self.send_header('ETag',etag)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        try: self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError): pass
    def allowed(self):
        return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
    def do_GET(self):
        if not self.allowed(): return self.send(403,{'error':'Use the printed 127.0.0.1 address'})
        if self.path=='/':
            return self.send(200,(ROOT/'static'/'index.html').read_text(encoding='utf-8').replace('__TOKEN__',TOKEN).replace('__BUILD__',BUILD),'text/html; charset=utf-8')
        if self.path in ('/static/console.css', '/static/console.js'):
            name = self.path.rsplit('/', 1)[-1]
            mime = 'text/javascript; charset=utf-8' if name.endswith('.js') else 'text/css; charset=utf-8'
            return self.send(200, (ROOT/'static'/name).read_bytes(), mime)
        if self.path=='/api/version': return self.send(200,{'build':BUILD,'features':['wheel-area','phone-object-detector','action-popups','strong-alert-sound','three-second-head-turn','repeated-turn-counter','advanced-driver-monitoring','local-blackbox','local-face-registry','figma-third-eye-ui','full-frame-fire-smoke'], 'feature_groups':FEATURES})
        if self.path=='/api/model-status':
            ready=verified(MODEL_PATH)
            return self.send(200,{'available':ready,'status':'Verified SafeDrive weights present; start monitoring to load' if ready else 'Missing or invalid SafeDrive weights: run DOWNLOAD_DRIVER_MODEL.cmd','fire_model_present':(FIRE_MODEL_PATH.is_file() or CUSTOM_MODEL_PATH.is_file())})
        if self.path=='/api/phone/ports':
            if self.headers.get('X-Session-Token')!=TOKEN: return self.send(403,{'error':'Request rejected'})
            try:
                from serial.tools import list_ports
                ports=[{'port':p.device,'description':p.description} for p in list_ports.comports() if p.device.upper().startswith('COM')]
                return self.send(200,{'ports':ports})
            except Exception as exc:
                return self.send(200,{'ports':[],'error':str(exc)})
        if self.path=='/api/status': return self.send(200,monitor.snapshot())
        if self.path.split('?')[0]=='/frame.jpg':
            with monitor.lock:
                frame=monitor.jpeg
                tag='"'+str(getattr(monitor,'jpeg_at',getattr(monitor,'frame_at',0)))+'"'
            if frame and self.headers.get('If-None-Match')==tag:
                return self.send(304,b'','image/jpeg',etag=tag)
            return self.send(200,frame,'image/jpeg',etag=tag) if frame else self.send(204,b'','image/jpeg')
        if self.path=='/api/face/list':
            if self.headers.get('X-Session-Token')!=TOKEN: return self.send(403,{'error':'Request rejected'})
            return self.send(200,{'drivers':monitor.faces.list_registered()})
        if self.path=='/api/report': return self.send(200,monitor.report())
        return self.send(404,{'error':'Not found'})
    def do_POST(self):
        if not self.allowed() or self.headers.get('X-Session-Token')!=TOKEN:
            return self.send(403,{'error':'Request rejected'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<=n<=4096: raise ValueError('Request too large')
            data=json.loads(self.rfile.read(n) or b'{}')
            if self.path=='/api/cameras':
                try:
                    cameras=monitor.available_cameras()
                except (ImportError, RuntimeError):
                    return self.send(503,{'error':'Camera scan unavailable. Run SETUP_WINDOWS.cmd and check camera access.'})
                if cameras is None:
                    return self.send(409,{'error':'Stop monitoring before scanning for cameras.'})
                return self.send(200,{'cameras':cameras,'devices':[monitor.camera_devices[i] for i in cameras]})
            if self.path=='/api/start':
                camera=int(data.get('camera',0))
                if not (0<=camera<=8 or camera in monitor.camera_devices): raise ValueError('Refresh cameras and select an available device')
                monitor.start(camera)
            elif self.path=='/api/stop': monitor.stop()
            elif self.path=='/api/calibrate':
                with monitor.lock:
                    monitor.engine.calibrate(); monitor.tier_risk.reset(); monitor.driving.reset(); monitor.advanced.reset()
            elif self.path=='/api/face/enable':
                enabled=data.get('enabled')
                if not isinstance(enabled,bool):raise ValueError('enabled must be boolean')
                with monitor.faces.lock:
                    monitor.faces.enabled=enabled
                    monitor.faces.name=None
                    monitor.faces.status='Waiting for face' if enabled else 'Disabled'
            elif self.path=='/api/face/register':
                if data.get('consent') is not True:raise ValueError('Consent is required for face registration')
                with monitor.lock:jpeg=monitor.jpeg
                monitor.faces.register(data.get('name',''),jpeg)
            elif self.path=='/api/phone/connect':
                with monitor.lock:
                    monitor.auto_sos=False
                    monitor.crash.reset()
                    monitor.emergency_cues.reset()
                monitor.phone.connect(data.get('port',''))
            elif self.path=='/api/phone/arm':
                enabled=data.get('enabled')
                if not isinstance(enabled,bool):raise ValueError('enabled must be boolean')
                if enabled:
                    if not monitor.phone.refresh_readiness():raise ValueError(monitor.phone.snapshot()['detail'])
                with monitor.lock:
                    monitor.auto_sos=enabled
                    monitor.emergency_cues.reset()
            elif self.path=='/api/crash/arm':
                enabled=data.get('enabled')
                if not isinstance(enabled,bool):raise ValueError('enabled must be boolean')
                with monitor.lock:
                    now=time.monotonic()
                    link=monitor.phone.snapshot()
                    if enabled:
                        if monitor.crash.deadline is not None:raise ValueError('Cancel the current countdown before rearming.')
                        if data.get('mounted') is not True:raise ValueError('Confirm the phone is securely mounted.')
                        if not monitor.thread or not monitor.thread.is_alive() or monitor.stop_event.is_set() or now-getattr(monitor,'frame_at',0)>1.5:raise ValueError('Start live camera monitoring first.')
                        if not link['motion_supported'] or link['status']!='Connected' or not link['emergency_ready'] or not motion_ready(link['motion'],now):raise ValueError('Connect R20 Relay with automatic calling enabled and fresh accelerometer + gyroscope readings.')
                    monitor.crash.arm(enabled,now)
            elif self.path=='/api/crash/cancel':
                with monitor.lock:
                    if monitor.crash.state in ('DISPATCHING','REQUEST QUEUED - CHECK PHONE','NOT SENT - CHECK RELAY'):
                        raise ValueError('Countdown ended. Check the phone; a queued request cannot be recalled.')
                    monitor.crash.cancel()
            elif self.path=='/api/phone/owner-alerts':
                if data.get('enabled') is not False:raise ValueError('R16 sends only chest emergency SMS and calls')
                monitor.auto_owner_alerts=False
            elif self.path=='/api/phone/disconnect':
                with monitor.lock:monitor.crash.reset()
                monitor.auto_sos=False
                monitor.auto_owner_alerts=False
                monitor.phone.close()
            elif self.path=='/api/wheel':
                area=validate_wheel(data.get('area'))
                with monitor.lock:
                    monitor.wheel=area; monitor.driving.reset()
            elif self.path=='/api/settings':
                with monitor.lock:
                    monitor.engine.update_settings(data); monitor.tier_risk.reset(); monitor.driving.reset(); monitor.advanced.reset(); monitor.engine.calibrate()
            else: return self.send(404,{'error':'Not found'})
            self.send(200,{'ok':True})
        except (ValueError,TypeError) as exc: self.send(400,{'error':str(exc)})

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    url=f'http://127.0.0.1:{server.server_port}'
    print(f'{BUILD} - LIVE DRIVER CONSOLE',flush=True)
    print(f'Open {url} on this laptop. Press Ctrl+C here to close the server.',flush=True)
    atexit.register(monitor.stop)
    if not args.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: monitor.stop(); server.server_close()

if __name__=='__main__': main()
