"""Actual app sampling; reports timing evidence without claiming detection accuracy."""
import json, re, socket, subprocess, sys, time, traceback, urllib.request, threading
from pathlib import Path
from statistics import mean

root=Path(__file__).resolve().parent
out=root/'performance'/('r7-'+time.strftime('%Y%m%d-%H%M%S'))
out.mkdir(parents=True,exist_ok=True)
lines=[]; samples=[]; server=None; failed=False; process=None
stop_load=threading.Event(); load_threads=[]; load_counts=[]
try:
    import psutil
except ImportError:
    psutil=None

def log(value):
    text=str(value); print(text,flush=True);lines.append(text)
def fetch(base,path,payload=None,token=None):
    headers={'Content-Type':'application/json'}
    if token:headers['X-Session-Token']=token
    req=urllib.request.Request(base+path,data=None if payload is None else json.dumps(payload).encode(),headers=headers)
    with urllib.request.urlopen(req,timeout=8) as response:return response.read().decode()
try:
    import torch
    log('Python: '+sys.executable)
    log('Torch: '+torch.__version__+'; CUDA available: '+str(torch.cuda.is_available()))
    if torch.cuda.is_available():
        log('GPU: '+torch.cuda.get_device_name(0))
        x=torch.ones((256,256),device='cuda');y=x@x;torch.cuda.synchronize()
        log('Actual CUDA matrix calculation: OK')
    log('Profiling face model alone on real camera frames; background detectors are not running yet.')
    try:
        isolated=subprocess.run([sys.executable,str(root/'isolated_face_r5.py')],cwd=root,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=45)
        (out/'isolated-face.log').write_text(isolated.stdout+'\n'+isolated.stderr,encoding='utf-8')
        for line in isolated.stdout.splitlines():
            if line.startswith('ISOLATED_FACE_JSON='):log(line)
        if isolated.returncode:log('Isolated phase unavailable; details saved. Continuing full app benchmark.')
    except subprocess.TimeoutExpired:
        log('Isolated profile timed out; continuing the full app benchmark.')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base='http://127.0.0.1:'+str(port)
    with (out/'server.log').open('w',encoding='utf-8') as handle:
        server=subprocess.Popen([sys.executable,str(root/'web_app.py'),'--port',str(port)],cwd=root,stdout=handle,stderr=subprocess.STDOUT)
    deadline=time.monotonic()+90;html=None
    while time.monotonic()<deadline:
        if server.poll() is not None:raise RuntimeError('Server exited; see server.log')
        try:html=fetch(base,'/');break
        except Exception:time.sleep(1)
    if html is None:raise RuntimeError('Server startup timed out')
    match=re.search(r"const\s+token\s*=\s*['\"]([^'\"]+)['\"]",html)
    if not match:raise RuntimeError('Session token not found')
    if psutil:
        from process_metrics import ProcessTreeSampler
        process=ProcessTreeSampler(server.pid);psutil.cpu_percent(None,percpu=True)
    log('Camera start: '+fetch(base,'/api/start',{'camera':0},match.group(1)))
    log('Dashboard '+base+'; sampling for 90 seconds')
    if '--stress' in sys.argv:
        def load_client():
            ok=errors=0
            while not stop_load.is_set():
                try:
                    with urllib.request.urlopen(base+'/frame.jpg',timeout=3) as response:response.read()
                    ok+=1
                except Exception:errors+=1
                stop_load.wait(.04)
            load_counts.append((ok,errors))
        for _ in range(3):
            t=threading.Thread(target=load_client,daemon=True);t.start();load_threads.append(t)
        log('Stress mode: three concurrent preview clients, up to 25 requests/sec each.')
    deadline=time.monotonic()+90
    while time.monotonic()<deadline:
        try:
            data=json.loads(fetch(base,'/api/status'))
            metrics={}
            if psutil:
                metrics={'cpu_per_core_percent':psutil.cpu_percent(None,percpu=True),'system_ram_percent':psutil.virtual_memory().percent,'project_process_tree':process.sample()}
            try:
                gpu=subprocess.run(['nvidia-smi','--query-gpu=utilization.gpu,memory.used,power.draw,temperature.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=3)
                if gpu.returncode==0:metrics['system_gpu_util_vram_power_temp']=gpu.stdout.strip()
            except (OSError,subprocess.TimeoutExpired):pass
            samples.append({'time':time.time(),'status':data,'resources':metrics})
            if metrics:log('Resources: '+json.dumps(metrics))
            log(json.dumps({k:data.get(k) for k in ('stage','fps','face_quality','calibration_seconds','calibration_reason','runtime','performance')},default=str))
            if data.get('stage')=='ERROR':log(data.get('message'));break
        except Exception as exc:log(repr(exc))
        time.sleep(3)
    usable=[s['status'] for s in samples[4:] if isinstance(s['status'].get('fps'),(int,float)) and s['status']['fps']>0]
    monitoring=[s for s in usable if s.get('stage') not in ('STARTING','CALIBRATING','UNAVAILABLE','ERROR')]
    for label,rows in [('All processing samples',usable),('Monitoring samples',monitoring)]:
        if rows:
            log(label+': mean FPS %.2f; samples %d'%(mean(d['fps'] for d in rows),len(rows)))
            for key in ('camera_read_ms','frame_age_ms','persist_ms','capture_ms','preprocess_ms','face_ms','jpeg_ms','loop_ms','aux_hands_ms','aux_body_ms','aux_objects_ms'):
                values=[d.get('performance',{}).get(key) for d in rows]
                values=sorted(v for v in values if isinstance(v,(int,float)))
                if values:log('%s mean %.2f ms, sampled p95 %.2f ms'%(key,mean(values),values[min(len(values)-1,int(len(values)*.95))]))
        else:log(label+': unavailable; do not treat calibration as completed')
    stop_load.set()
    for t in load_threads:t.join(timeout=4)
    if load_counts:log('HTTP preview requests completed/errors: '+str(load_counts))
    log('20 FPS requires <=50 ms average frame interval; not guaranteed by CUDA setup.')
    log('Asynchronous worker times overlap. Sampled stage timings are not end-to-end camera latency.')
    log('No labelled accuracy evaluation performed. All inference resolutions and weights retained.')
    log('Dashboard left running: '+base)
except Exception:
    failed=True;log(traceback.format_exc())
finally:
    stop_load.set()
    (out/'status.json').write_text(json.dumps(samples,indent=2,default=str),encoding='utf-8')
    report=out/'REPORT.txt';report.write_text('\n'.join(lines),encoding='utf-8')
    print('REPORT: '+str(report),flush=True)
    try:
        import os
        os.startfile(str(report))
    except Exception:pass

if failed:raise SystemExit(1)
