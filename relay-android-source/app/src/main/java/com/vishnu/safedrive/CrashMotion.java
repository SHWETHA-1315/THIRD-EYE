package com.vishnu.safedrive;

// Experimental motion evidence. Never places calls or declares a crash.
import android.content.Context;
import android.hardware.*;
import android.os.SystemClock;
import org.json.*;

final class CrashMotion implements SensorEventListener {
    private final SensorManager manager;
    private final Sensor accel, gyro;
    private boolean active, available;
    private long started, accelAt, gyroAt, lastHigh, impact;
    private double angular;
    CrashMotion(Context context) {
        manager=(SensorManager)context.getSystemService(Context.SENSOR_SERVICE);
        accel=manager==null?null:manager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
        gyro=manager==null?null:manager.getDefaultSensor(Sensor.TYPE_GYROSCOPE);
    }
    synchronized void start(){
        if(active || accel==null || gyro==null)return;
        started=SystemClock.elapsedRealtime();
        active=true;
        boolean a=manager.registerListener(this,accel,SensorManager.SENSOR_DELAY_GAME);
        boolean g=manager.registerListener(this,gyro,SensorManager.SENSOR_DELAY_GAME);
        available=a&&g;
        if(!available)stop();
    }
    synchronized void stop(){
        active=false;available=false;
        if(manager!=null)manager.unregisterListener(this);
        accelAt=gyroAt=lastHigh=impact=0;angular=0;
    }
    @Override public synchronized void onSensorChanged(SensorEvent e){
        if(!active || !available)return;
        long now=SystemClock.elapsedRealtime();
        double magnitude=Math.sqrt(e.values[0]*e.values[0]+e.values[1]*e.values[1]+e.values[2]*e.values[2]);
        if(e.sensor.getType()==Sensor.TYPE_GYROSCOPE){angular=magnitude;gyroAt=now;return;}
        if(e.sensor.getType()!=Sensor.TYPE_ACCELEROMETER)return;
        accelAt=now;
        double change=Math.abs(magnitude-9.81);
        if(now-started<1000)return;
        boolean strong=change>=28;
        boolean pair=strong && lastHigh>0 && now-lastHigh<=250;
        boolean rotation=change>=15 && angular>=3.5 && now-gyroAt<=300 && gyroAt>0;
        if((pair||rotation) && (impact==0||now-impact>3000))impact=now;
        lastHigh=strong?now:0;
    }
    @Override public void onAccuracyChanged(Sensor s,int accuracy){}
    synchronized void put(JSONObject reply) throws JSONException {
        long now=SystemClock.elapsedRealtime();
        boolean ready=active&&available&&now-started>=1000&&accelAt>0&&gyroAt>0&&now-accelAt<=1000&&now-gyroAt<=1000;
        reply.put("motion_ready",ready);
        if(ready&&impact>0&&now-impact<=5000){
            reply.put("impact_id",Long.toString(impact));
            reply.put("impact_age_ms",now-impact);
        }
    }
}
