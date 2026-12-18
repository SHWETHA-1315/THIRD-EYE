package com.vishnu.safedrive;
import android.content.*;
import org.json.*;
import java.text.SimpleDateFormat;
import java.util.*;
final class RelayStore {
 static final Object LOCK=new Object();
 static SharedPreferences prefs(Context c){return c.getSharedPreferences("relay",Context.MODE_PRIVATE);}
 static void log(Context c,String message){synchronized(LOCK){SharedPreferences p=prefs(c);String stamp=new SimpleDateFormat("HH:mm:ss",Locale.US).format(new Date());String lines=stamp+"  "+message+"\n"+p.getString("log","");if(lines.length()>6000)lines=lines.substring(0,6000);p.edit().putString("log",lines).apply();}}
 static JSONObject record(Context c,String id){try{return new JSONObject(prefs(c).getString("event_"+id,"{}"));}catch(JSONException e){return new JSONObject();}}
 static void putRecord(Context c,String id,JSONObject value){synchronized(LOCK){SharedPreferences p=prefs(c);LinkedHashSet<String> ids=new LinkedHashSet<>(Arrays.asList(p.getString("ids","").split(",")));ids.remove("");ids.remove(id);ids.add(id);SharedPreferences.Editor edit=p.edit().putString("event_"+id,value.toString());while(ids.size()>100){String old=ids.iterator().next();ids.remove(old);edit.remove("event_"+old);}edit.putString("ids",android.text.TextUtils.join(",",ids)).commit();}}
 static String state(Context c,String id){JSONObject o=record(c,id);int total=o.optInt("total",0),ok=o.optInt("sent",0),fail=o.optInt("failed",0);if(total==0)return o.optString("state","UNKNOWN");if(fail>0)return ok+fail>=total?(ok>0?"SMS_PARTIAL_FAILURE":"SMS_FAILED"):"SMS_FAILURE_PENDING";return ok==total?"SMS_SENT":"SMS_PENDING";}
 static void status(Context c,String value){prefs(c).edit().putString("status",value).apply();}
}
