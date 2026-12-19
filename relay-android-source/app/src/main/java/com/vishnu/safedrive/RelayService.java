package com.vishnu.safedrive;

import android.Manifest;
import android.app.*;
import android.bluetooth.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.*;
import android.telephony.*;
import android.location.*;
import android.net.Uri;
import android.telecom.TelecomManager;
import org.json.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import java.util.Locale;

public class RelayService extends Service {
 static final UUID SPP=UUID.fromString("00001101-0000-1000-8000-00805F9B34FB");
 private volatile boolean active=false;
 private volatile BluetoothServerSocket server;
 private volatile BluetoothSocket client;
 private final ExecutorService worker=Executors.newSingleThreadExecutor();
 private final ScheduledExecutorService guard=Executors.newSingleThreadScheduledExecutor();
 private PowerManager.WakeLock wake;
 private CrashMotion crashMotion;
 private String trusted;
 private List<String> recipients;
 @Override public void onCreate(){super.onCreate();crashMotion=new CrashMotion(this);NotificationManager nm=getSystemService(NotificationManager.class);nm.createNotificationChannel(new NotificationChannel("relay","Bluetooth SOS relay",NotificationManager.IMPORTANCE_LOW));}
 @Override public int onStartCommand(Intent intent,int flags,int startId){
  if(intent!=null&&"STOP".equals(intent.getAction())){stopSelf();return START_NOT_STICKY;}
  if(active)return START_NOT_STICKY;
  try{
   if(checkSelfPermission(Manifest.permission.SEND_SMS)!=PackageManager.PERMISSION_GRANTED)throw new IllegalStateException("Allow SMS permission first");
   if(Build.VERSION.SDK_INT>=31&&checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)!=PackageManager.PERMISSION_GRANTED)throw new IllegalStateException("Allow Nearby devices permission first");
   trusted=RelayStore.prefs(this).getString("laptop","");if(!BluetoothAdapter.checkBluetoothAddress(trusted))throw new IllegalStateException("Choose a paired laptop");
   recipients=RelayRules.contacts(RelayStore.prefs(this).getString("contacts",""));
   BluetoothManager bm=getSystemService(BluetoothManager.class);if(bm==null||bm.getAdapter()==null||!bm.getAdapter().isEnabled())throw new IllegalStateException("Turn on Bluetooth");
   if(Build.VERSION.SDK_INT>=29){int serviceTypes=ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE;if(checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED||checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED)serviceTypes|=ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION;startForeground(10,notification("Waiting for laptop"),serviceTypes);}else startForeground(10,notification("Waiting for laptop"));active=true;RelayStore.prefs(this).edit().putBoolean("active",true).apply();setStatus("Waiting for laptop");
   PowerManager pm=getSystemService(PowerManager.class);wake=pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"SafeDriveRelay:Bluetooth");wake.acquire(12*60*60*1000L);
   guard.schedule(()->{RelayStore.log(this,"12-hour relay session ended. Open app to restart.");stopSelf();},12,TimeUnit.HOURS);
   crashMotion.start();worker.execute(()->listen(bm.getAdapter()));
  }catch(Exception e){RelayStore.log(this,"Cannot start: "+e.getMessage());RelayStore.status(this,"Stopped: "+e.getMessage());stopSelf();}
  return START_NOT_STICKY;
 }
 private Notification notification(String message){
  PendingIntent open=PendingIntent.getActivity(this,1,new Intent(this,MainActivity.class),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
  PendingIntent stop=PendingIntent.getService(this,2,new Intent(this,RelayService.class).setAction("STOP"),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
  return new Notification.Builder(this,"relay").setSmallIcon(com.vishnu.safedrive.R.drawable.ic_launcher).setContentTitle("THIRD EYE Relay active").setContentText(message).setContentIntent(open).setOngoing(true).addAction(new Notification.Action.Builder(null,"Stop relay",stop).build()).build();
 }
 private void setStatus(String s){RelayStore.status(this,s);if(active)getSystemService(NotificationManager.class).notify(10,notification(s));}
 @android.annotation.SuppressLint("MissingPermission")
 private void listen(BluetoothAdapter adapter){
  try{
   server=adapter.listenUsingRfcommWithServiceRecord("THIRD EYE Relay",SPP);
   RelayStore.log(this,"Relay started. Waiting for armed emergency requests.");
   while(active){
    setStatus("Waiting for laptop");BluetoothSocket socket=server.accept();client=socket;
    if(!active){close(socket);break;}
    if(!trusted.equalsIgnoreCase(socket.getRemoteDevice().getAddress())){RelayStore.log(this,"Rejected a device other than the selected laptop");close(socket);client=null;continue;}
    setStatus("Laptop connected");RelayStore.log(this,"Trusted laptop connected");
    try{readMessages(socket);}catch(IOException e){if(active)RelayStore.log(this,"Laptop disconnected; waiting to reconnect");}
    finally{close(socket);client=null;}
   }
  }catch(Exception e){if(active){RelayStore.log(this,"Bluetooth stopped: "+e.getMessage());RelayStore.status(this,"Bluetooth stopped — tap Start to retry");stopSelf();}}
 }
 private void readMessages(BluetoothSocket socket)throws IOException{
  InputStream input=socket.getInputStream();OutputStream output=socket.getOutputStream();ByteArrayOutputStream line=new ByteArrayOutputStream();
  while(active){int b=input.read();if(b<0)throw new EOFException();if(b=='\n'){
    String raw=line.toString(StandardCharsets.UTF_8.name());line.reset();String reply=handle(raw);output.write((reply+"\n").getBytes(StandardCharsets.UTF_8));output.flush();
   }else{if(line.size()>=2048)throw new IOException("Oversized Bluetooth message");line.write(b);}}
 }
 private String response(String id,boolean accepted,String state){JSONObject r=new JSONObject();try{r.put("v",1).put("id",id).put("accepted",accepted).put("status",state);}catch(JSONException ignored){}return r.toString();}
 private String handle(String raw){String id="";
  try{JSONObject o=new JSONObject(raw);id=o.optString("id","");if(o.optInt("v",0)!=1||!RelayRules.validId(id))return response(id,false,"INVALID_PROTOCOL");String type=o.optString("type","");
   if("PING".equals(type)){JSONObject pong=new JSONObject(response(id,true,"CONNECTED"));pong.put("emergency_ready",emergencyReady());pong.put("relay_version",20);pong.put("motion_supported",true);pong.put("readiness_reason",readinessReason());return pong.toString();}
   if("MOTION".equals(type)){JSONObject reply=new JSONObject(response(id,true,"MOTION"));crashMotion.put(reply);reply.put("emergency_ready",emergencyReady());return reply.toString();}
   if("STATUS".equals(type))return response(id,true,RelayStore.state(this,id));
   if(!"SOS".equals(type))return response(id,false,"UNKNOWN_TYPE");
   synchronized(RelayStore.LOCK){
    if(!active)return response(id,false,"STOPPED");
    if(RelayStore.record(this,id).length()>0)return response(id,true,RelayStore.state(this,id));
    long now=System.currentTimeMillis();
    if(!o.optBoolean("call",false))return response(id,false,"EMERGENCY_ONLY");
    if(!RelayStore.prefs(this).getBoolean("auto_call_enabled",false))return response(id,false,"EMERGENCY_DISABLED_IN_APP");
    // Reserve the incident ID before any real action; duplicate packets cannot redial.
    RelayStore.putRecord(this,id,new JSONObject().put("state","EMERGENCY_PROCESSING").put("time",now));
    String reason=RelayRules.clean(o.optString("message","Driver emergency"),120);
    String callState=placeEmergencyCall();RelayStore.log(this,"Emergency call: "+callState);RelayStore.prefs(this).edit().putString("call",callState).apply();
    String location=locationText();String text="THIRD EYE EMERGENCY\nReason: "+reason+"\n"+location;
    try{return queueSms(id,text,now,callState,reason,location);}catch(Exception e){RelayStore.putRecord(this,id,new JSONObject().put("state","SMS_FAILED_"+callState).put("time",now));RelayStore.prefs(this).edit().putString("sms","SMS failed: "+e.getClass().getSimpleName()).apply();return response(id,false,"SMS_FAILED_"+callState);}
   }
  }catch(Exception e){RelayStore.log(this,"Rejected message: "+e.getClass().getSimpleName());return response(id,false,"INVALID_MESSAGE");}
 }
 @SuppressWarnings("deprecation")
 private String locationText(){
  if(checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)!=PackageManager.PERMISSION_GRANTED&&checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)!=PackageManager.PERMISSION_GRANTED)return "GPS: permission not granted";
  try{LocationManager lm=(LocationManager)getSystemService(LOCATION_SERVICE);if(lm==null)return "GPS: unavailable";Location best=null;long now=System.currentTimeMillis();
   for(String provider:lm.getProviders(true)){try{Location loc=lm.getLastKnownLocation(provider);if(loc!=null&&(best==null||loc.getTime()>best.getTime()))best=loc;}catch(SecurityException ignored){}}
   if(best==null||now-best.getTime()>2*60*1000L){
    String provider=lm.isProviderEnabled(LocationManager.GPS_PROVIDER)?LocationManager.GPS_PROVIDER:LocationManager.NETWORK_PROVIDER;
    java.util.concurrent.CountDownLatch latch=new java.util.concurrent.CountDownLatch(1);java.util.concurrent.atomic.AtomicReference<Location> fresh=new java.util.concurrent.atomic.AtomicReference<>();
    LocationListener listener=new LocationListener(){public void onLocationChanged(Location location){fresh.set(location);latch.countDown();}public void onProviderEnabled(String p){}public void onProviderDisabled(String p){latch.countDown();}public void onStatusChanged(String p,int status,Bundle extras){}};
    try{lm.requestSingleUpdate(provider,listener,Looper.getMainLooper());latch.await(2500,TimeUnit.MILLISECONDS);}catch(Exception ignored){}finally{try{lm.removeUpdates(listener);}catch(Exception ignored){}}
    Location updated=fresh.get();if(updated!=null&&(best==null||updated.getTime()>best.getTime()))best=updated;
   }
   if(best==null||now-best.getTime()>5*60*1000L)return "GPS: no recent fix available";
   String link=String.format(Locale.US,"https://maps.google.com/?q=%.6f,%.6f",best.getLatitude(),best.getLongitude());
   String result="Location (phone, "+Math.max(0,(System.currentTimeMillis()-best.getTime())/1000)+"s old): "+link;RelayStore.prefs(this).edit().putString("lastLocation",result).apply();return result;
  }catch(Exception e){return "GPS: unavailable ("+e.getClass().getSimpleName()+")";}
 }
 private String queueSms(String id,String message,long now,String callState,String reason,String location)throws JSONException{
  if(checkSelfPermission(Manifest.permission.SEND_SMS)!=PackageManager.PERMISSION_GRANTED)throw new SecurityException("SMS permission required");
  int sub=SubscriptionManager.getDefaultSmsSubscriptionId();
  if(sub<0||sub==SubscriptionManager.DEFAULT_SUBSCRIPTION_ID)throw new IllegalStateException("Set default SMS SIM");
  SmsManager sms=Build.VERSION.SDK_INT>=31?getSystemService(SmsManager.class).createForSubscriptionId(sub):SmsManager.getSmsManagerForSubscriptionId(sub);
  ArrayList<String> parts=sms.divideMessage(message);JSONObject r=new JSONObject().put("state","SMS_QUEUED").put("total",parts.size()).put("sent",0).put("failed",0).put("done",new JSONObject()).put("time",now);
  RelayStore.putRecord(this,id,r);RelayStore.prefs(this).edit().putLong("lastSos",now).putString("sms","SMS queued — waiting for carrier result").putString("lastLocation",location).putString("lastAlertText",reason).commit();
  RelayStore.log(this,"Emergency received; queueing SMS with location status for the primary trusted contact");
  for(int n=0;n<1;n++){
   String number=recipients.get(n);ArrayList<PendingIntent> callbacks=new ArrayList<>();
   for(int p=0;p<parts.size();p++){
    Intent result=new Intent(this,SmsResultReceiver.class).setAction("com.vishnu.safedrive.SMS_SENT").setData(android.net.Uri.parse("safedrive://sms/"+id+"/"+n+"/"+p)).putExtra("id",id).putExtra("part",n+"_"+p).putExtra("number","…"+number.substring(Math.max(0,number.length()-4)));
    callbacks.add(PendingIntent.getBroadcast(this,0,result,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT));
   }
   try{sms.sendMultipartTextMessage(number,null,parts,callbacks,null);}catch(Exception e){
    for(PendingIntent callback:callbacks)try{callback.send(this,SmsManager.RESULT_ERROR_GENERIC_FAILURE,null);}catch(PendingIntent.CanceledException ignored){}
    RelayStore.log(this,"SMS submission failed: "+e.getClass().getSimpleName());
   }
  }
  return response(id,true,"SMS_QUEUED_"+callState);
 }
 private String readinessReason(){
  if(!RelayStore.prefs(this).getBoolean("auto_call_enabled",false))return "On phone: Stop relay, enable automatic call, Save settings, Start relay";
  if(checkSelfPermission(Manifest.permission.CALL_PHONE)!=PackageManager.PERMISSION_GRANTED)return "Allow Phone permission on the relay app";
  if(checkSelfPermission(Manifest.permission.SEND_SMS)!=PackageManager.PERMISSION_GRANTED)return "Allow SMS permission on the relay app";
  if(checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)!=PackageManager.PERMISSION_GRANTED&&checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)!=PackageManager.PERMISSION_GRANTED)return "Allow Location permission on the relay app";
  if(recipients==null||recipients.isEmpty())return "Save a primary trusted contact";
  return "Emergency call + GPS SMS ready";
 }
 private boolean emergencyReady(){return readinessReason().equals("Emergency call + GPS SMS ready");}
 @SuppressWarnings("MissingPermission")
 private String placeEmergencyCall(){
  if(!RelayStore.prefs(this).getBoolean("auto_call_enabled",false))return "CALL_DISABLED_IN_APP";
  if(checkSelfPermission(Manifest.permission.CALL_PHONE)!=PackageManager.PERMISSION_GRANTED)return "CALL_PERMISSION_REQUIRED";
  if(recipients==null||recipients.isEmpty())return "NO_EMERGENCY_CONTACT";
  try{TelecomManager telecom=getSystemService(TelecomManager.class);if(telecom==null)return "TELECOM_UNAVAILABLE";telecom.placeCall(Uri.fromParts("tel",recipients.get(0),null),new Bundle());return "CALL_REQUESTED_TO_PRIMARY_CONTACT";}catch(Exception e){return "CALL_FAILED_"+e.getClass().getSimpleName();}
 }
 private static void close(Closeable c){try{if(c!=null)c.close();}catch(IOException ignored){}}
 @Override public void onDestroy(){active=false;if(crashMotion!=null)crashMotion.stop();close(client);close(server);worker.shutdownNow();guard.shutdownNow();if(wake!=null&&wake.isHeld())wake.release();RelayStore.prefs(this).edit().putBoolean("active",false).apply();String s=RelayStore.prefs(this).getString("status","");if(!s.startsWith("Bluetooth stopped")&&!s.startsWith("Stopped:"))RelayStore.status(this,"Relay stopped");stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy();}
 @Override public IBinder onBind(Intent intent){return null;}
}
