package com.vishnu.safedrive;

import android.Manifest;
import android.app.*;
import android.bluetooth.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.text.InputType;
import android.view.*;
import android.widget.*;
import java.util.*;

public class MainActivity extends Activity {
 static final String DEFAULT_MESSAGE="THIRD EYE emergency alert: a driver safety event was detected. Please check the driver immediately.";
 private final int ink=Color.rgb(34,53,44),muted=Color.rgb(104,117,107),blue=Color.rgb(198,92,36),green=Color.rgb(39,71,58);
 private TextView status,sms,log,permission;
 private EditText contacts;
 private CheckBox autoCall;
 private Spinner laptops;
 private Button start,save,refresh,pair;
 private final ArrayList<BluetoothDevice> devices=new ArrayList<>();
 private final Handler handler=new Handler(Looper.getMainLooper());
 private String pending="";
 private final Runnable tick=new Runnable(){public void run(){render();handler.postDelayed(this,1000);}};
 @Override public void onCreate(Bundle state){super.onCreate(state);buildUi();refreshLaptops();handler.post(tick);}
 private int dp(float x){return (int)(x*getResources().getDisplayMetrics().density+.5f);}
 private TextView text(String s,int size,int color){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);t.setPadding(0,dp(5),0,dp(5));return t;}
 private LinearLayout card(LinearLayout root){LinearLayout c=new LinearLayout(this);c.setOrientation(LinearLayout.VERTICAL);c.setPadding(dp(18),dp(14),dp(18),dp(14));GradientDrawable bg=new GradientDrawable();bg.setColor(Color.WHITE);bg.setCornerRadius(dp(18));c.setBackground(bg);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(14);root.addView(c,lp);return c;}
 private Button button(String label){Button b=new Button(this);b.setText(label);b.setAllCaps(false);b.setTextColor(blue);return b;}
 private EditText input(String hint){EditText e=new EditText(this);e.setTextColor(ink);e.setTextSize(16);e.setHint(hint);e.setPadding(dp(8),dp(8),dp(8),dp(8));return e;}
 private void buildUi(){
  ScrollView sc=new ScrollView(this);sc.setFillViewport(true);sc.setBackgroundColor(Color.rgb(247,241,232));LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(dp(20),dp(16),dp(20),dp(24));sc.addView(root);
  root.setOnApplyWindowInsetsListener((v,i)->{v.setPadding(dp(20)+i.getSystemWindowInsetLeft(),dp(16)+i.getSystemWindowInsetTop(),dp(20)+i.getSystemWindowInsetRight(),dp(24)+i.getSystemWindowInsetBottom());return i;});
  TextView title=text("THIRD EYE",29,green);title.setTypeface(null,Typeface.BOLD);root.addView(title);root.addView(text("OFFLINE DRIVER SAFETY RELAY",13,muted));
  LinearLayout state=card(root);state.addView(text("CONNECTION",12,blue));status=text("Relay stopped",22,ink);state.addView(status);sms=text("No SMS queued yet",14,muted);state.addView(sms);
  LinearLayout actions=new LinearLayout(this);start=button("Start relay");Button stop=button("Stop");actions.addView(start,new LinearLayout.LayoutParams(0,-2,1));actions.addView(stop,new LinearLayout.LayoutParams(0,-2,1));state.addView(actions);
  state.addView(text("While started, valid SOS alerts from your selected laptop request a call and send GPS SMS to the first saved trusted number.",13,muted));
  start.setOnClickListener(v->{pending="start";ensurePermissions();});stop.setOnClickListener(v->{stopService(new Intent(this,RelayService.class));RelayStore.status(this,"Relay stopped");RelayStore.prefs(this).edit().putBoolean("active",false).apply();render();});
  LinearLayout laptop=card(root);laptop.addView(text("Your laptop",20,ink));laptops=new Spinner(this);laptop.addView(laptops,new LinearLayout.LayoutParams(-1,dp(52)));
  LinearLayout pairButtons=new LinearLayout(this);pair=button("Pair laptop");refresh=button("Refresh");pairButtons.addView(pair,new LinearLayout.LayoutParams(0,-2,1));pairButtons.addView(refresh,new LinearLayout.LayoutParams(0,-2,1));laptop.addView(pairButtons);
  laptop.addView(text("Pair once in Windows Bluetooth settings. Then select the laptop here and open its outgoing Bluetooth COM port with the supplied sender.",13,muted));
  pair.setOnClickListener(v->{pending="pair";ensurePermissions();});refresh.setOnClickListener(v->{pending="refresh";ensurePermissions();});
  LinearLayout config=card(root);config.addView(text("SOS contacts",20,ink));contacts=input("+919876543210\nFirst number = primary trusted contact");contacts.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE);contacts.setMinLines(2);contacts.setText(RelayStore.prefs(this).getString("contacts",""));config.addView(contacts);
  autoCall=new CheckBox(this);autoCall.setText("Enable automatic call + location SMS to primary trusted contact (armed chest or crash SOS)");autoCall.setTextColor(ink);autoCall.setChecked(RelayStore.prefs(this).getBoolean("auto_call_enabled",false));config.addView(autoCall);
  save=button("Save settings");config.addView(save);save.setOnClickListener(v->{if(saveSettings())Toast.makeText(this,"Settings saved",Toast.LENGTH_SHORT).show();});
  permission=text("",13,muted);config.addView(permission);
  LinearLayout history=card(root);history.addView(text("Message status",20,ink));log=text("No events yet",13,muted);history.addView(log);
  root.addView(text("Emergency SMS includes the phone's latest available GPS fix when location permission is granted. Automatic calling is optional and calls and sends SMS to the first saved contact only after the laptop issues an armed chest or experimental crash SOS. Recent phone location is collected while the opt-in Relay is running; no coordinates are sent except in an SOS. SMS needs a SIM and cellular signal. Bluetooth, GPS and SMS do not need internet.",12,muted));
  root.addView(text("Keep the relay notification active. If Android stops the app, reopen and tap Start. Each relay session runs for up to 12 hours.",12,muted));
  setContentView(sc);
 }
 private boolean has(String p){return checkSelfPermission(p)==PackageManager.PERMISSION_GRANTED;}
 private void ensurePermissions(){ArrayList<String> required=new ArrayList<>();if("start".equals(pending)&&!has(Manifest.permission.SEND_SMS))required.add(Manifest.permission.SEND_SMS);if("start".equals(pending)&&!has(Manifest.permission.ACCESS_FINE_LOCATION)&&!has(Manifest.permission.ACCESS_COARSE_LOCATION)){required.add(Manifest.permission.ACCESS_FINE_LOCATION);required.add(Manifest.permission.ACCESS_COARSE_LOCATION);}if("start".equals(pending)&&autoCall!=null&&autoCall.isChecked()&&!has(Manifest.permission.CALL_PHONE))required.add(Manifest.permission.CALL_PHONE);if(Build.VERSION.SDK_INT>=31){if(!has(Manifest.permission.BLUETOOTH_CONNECT))required.add(Manifest.permission.BLUETOOTH_CONNECT);if("pair".equals(pending)&&!has(Manifest.permission.BLUETOOTH_ADVERTISE))required.add(Manifest.permission.BLUETOOTH_ADVERTISE);}if(Build.VERSION.SDK_INT>=33&&!has(Manifest.permission.POST_NOTIFICATIONS))required.add(Manifest.permission.POST_NOTIFICATIONS);if(!required.isEmpty()){requestPermissions(required.toArray(new String[0]),7);return;}performPending();}
 @Override public void onRequestPermissionsResult(int request,String[] permissions,int[] results){super.onRequestPermissionsResult(request,permissions,results);if(request==7){if(("start".equals(pending)&&!has(Manifest.permission.SEND_SMS))||(Build.VERSION.SDK_INT>=31&&!has(Manifest.permission.BLUETOOTH_CONNECT))){Toast.makeText(this,"Allow SMS and Nearby devices in app permissions",Toast.LENGTH_LONG).show();return;}if("pair".equals(pending)&&Build.VERSION.SDK_INT>=31&&!has(Manifest.permission.BLUETOOTH_ADVERTISE)){Toast.makeText(this,"Allow Nearby devices for pairing",Toast.LENGTH_LONG).show();return;}performPending();}}
 @android.annotation.SuppressLint("MissingPermission")
 private void performPending(){BluetoothManager bm=getSystemService(BluetoothManager.class);BluetoothAdapter a=bm==null?null:bm.getAdapter();if(a==null){Toast.makeText(this,"Bluetooth is unavailable on this phone",Toast.LENGTH_LONG).show();return;}if(!a.isEnabled()){startActivityForResult(new Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE),8);return;}
  String action=pending;pending="";if("pair".equals(action)){startActivity(new Intent(BluetoothAdapter.ACTION_REQUEST_DISCOVERABLE).putExtra(BluetoothAdapter.EXTRA_DISCOVERABLE_DURATION,120));return;}
  if("start".equals(action)&&autoCall.isChecked()&&(!has(Manifest.permission.CALL_PHONE)||(!has(Manifest.permission.ACCESS_FINE_LOCATION)&&!has(Manifest.permission.ACCESS_COARSE_LOCATION)))){status.setText("Allow Phone and Location permissions before starting emergency relay");Toast.makeText(this,"Allow Phone and Location in app permissions, then Start relay",Toast.LENGTH_LONG).show();return;}
  refreshLaptops();if("start".equals(action)&&saveSettings()){startForegroundService(new Intent(this,RelayService.class));status.setText("Starting relay…");start.setEnabled(false);}
 }
 @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==8&&result==RESULT_OK)performPending();}
 @android.annotation.SuppressLint("MissingPermission")
 private void refreshLaptops(){if(laptops==null)return;String selected=RelayStore.prefs(this).getString("laptop","");if(!devices.isEmpty()&&laptops.getSelectedItemPosition()>0&&laptops.getSelectedItemPosition()<=devices.size())selected=devices.get(laptops.getSelectedItemPosition()-1).getAddress();devices.clear();ArrayList<String> names=new ArrayList<>();names.add("Select your paired Windows laptop");int pick=0;
  if(Build.VERSION.SDK_INT<31||has(Manifest.permission.BLUETOOTH_CONNECT))try{BluetoothManager manager=getSystemService(BluetoothManager.class);BluetoothAdapter a=manager==null?null:manager.getAdapter();if(a!=null){devices.addAll(a.getBondedDevices());devices.sort(Comparator.comparing(BluetoothDevice::getAddress));for(int i=0;i<devices.size();i++){BluetoothDevice d=devices.get(i);names.add((d.getName()==null?"Paired device":d.getName())+"\n"+d.getAddress());if(d.getAddress().equals(selected))pick=i+1;}}}catch(SecurityException ignored){}
  if(devices.isEmpty())names.set(0,"Pair your laptop, then Refresh");ArrayAdapter<String> adapter=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,names);adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);laptops.setAdapter(adapter);laptops.setSelection(pick);
 }
 private boolean serviceRunning(){ActivityManager am=getSystemService(ActivityManager.class);if(am==null)return false;for(ActivityManager.RunningServiceInfo s:am.getRunningServices(50))if(s.service.getClassName().equals(RelayService.class.getName()))return true;return false;}
 @android.annotation.SuppressLint("MissingPermission")
 private boolean saveSettings(){if(serviceRunning()){Toast.makeText(this,"Stop the relay before changing settings",Toast.LENGTH_SHORT).show();return false;}try{List<String> numbers=RelayRules.contacts(contacts.getText().toString());int pos=laptops.getSelectedItemPosition();if(pos<=0||pos>devices.size())throw new IllegalArgumentException("Pair and select your laptop first");RelayStore.prefs(this).edit().putString("contacts",android.text.TextUtils.join("\n",numbers)).putString("laptop",devices.get(pos-1).getAddress()).putBoolean("auto_call_enabled",autoCall!=null&&autoCall.isChecked()).commit();if(autoCall!=null&&autoCall.isChecked()&&!has(Manifest.permission.CALL_PHONE))Toast.makeText(this,"Automatic call is enabled in settings, but CALL_PHONE permission is still required.",Toast.LENGTH_LONG).show();return true;}catch(Exception e){Toast.makeText(this,e.getMessage(),Toast.LENGTH_LONG).show();return false;}}
 private void render(){if(status==null)return;boolean running=serviceRunning();String savedStatus=RelayStore.prefs(this).getString("status","Relay stopped");status.setText(running||savedStatus.startsWith("Stopped:")||savedStatus.startsWith("Bluetooth stopped")?savedStatus:"Relay stopped");status.setTextColor(running?green:muted);sms.setText(RelayStore.prefs(this).getString("sms","No SMS queued yet")+"\nCall: "+RelayStore.prefs(this).getString("call","Not requested")+"\n"+RelayStore.prefs(this).getString("lastLocation","No emergency location sent"));String lines=RelayStore.prefs(this).getString("log","");log.setText(lines.isEmpty()?"No events yet":lines);contacts.setEnabled(!running);laptops.setEnabled(!running);save.setEnabled(!running);pair.setEnabled(!running);refresh.setEnabled(!running);start.setEnabled(!running);if(autoCall!=null)autoCall.setEnabled(!running);permission.setText("SMS: "+(has(Manifest.permission.SEND_SMS)?"allowed":"needed")+"  •  GPS: "+(has(Manifest.permission.ACCESS_FINE_LOCATION)||has(Manifest.permission.ACCESS_COARSE_LOCATION)?"allowed":"unavailable")+"  •  Auto-call: "+(autoCall!=null&&autoCall.isChecked()?(has(Manifest.permission.CALL_PHONE)?"enabled":"permission needed"):"off")+"  •  Bluetooth: "+(Build.VERSION.SDK_INT<31||has(Manifest.permission.BLUETOOTH_CONNECT)?"allowed":"needed"));}
 @Override protected void onResume(){super.onResume();if(laptops!=null&&!serviceRunning())refreshLaptops();}
 @Override protected void onDestroy(){handler.removeCallbacksAndMessages(null);super.onDestroy();}
}
