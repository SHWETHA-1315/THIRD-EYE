package com.vishnu.safedrive;
import android.app.Activity;
import android.content.*;
import org.json.*;
public class SmsResultReceiver extends BroadcastReceiver {
 @Override public void onReceive(Context context,Intent intent){
  String id=intent.getStringExtra("id"),key=intent.getStringExtra("part");if(!RelayRules.validId(id)||key==null)return;
  synchronized(RelayStore.LOCK){try{
   JSONObject r=RelayStore.record(context,id);if(r.length()==0)return;
   JSONObject done=r.optJSONObject("done");if(done==null)done=new JSONObject();if(done.has(key))return;
   boolean success=getResultCode()==Activity.RESULT_OK;done.put(key,getResultCode());r.put("done",done);
   String count=success?"sent":"failed";r.put(count,r.optInt(count)+1);RelayStore.putRecord(context,id,r);
   String state=RelayStore.state(context,id);RelayStore.log(context,"SMS "+(success?"sent to carrier":"failed (code "+getResultCode()+")")+" • "+intent.getStringExtra("number")+" • "+state);
   RelayStore.prefs(context).edit().putString("sms",state.replace('_',' ')).apply();
  }catch(JSONException e){RelayStore.log(context,"Could not record SMS result");}}
 }
}
