package com.vishnu.safedrive;
import java.util.*;
public final class RelayRules {
 public static final long COOLDOWN_MS=60_000;
 private RelayRules(){}
 public static String phone(String input){String s=input.replaceAll("[\\s()\\-]","");if(!s.matches("\\+[1-9][0-9]{7,14}"))throw new IllegalArgumentException("Use international format, for example +919876543210");return s;}
 public static List<String> contacts(String raw){LinkedHashSet<String> values=new LinkedHashSet<>();for(String line:raw.split("[\\r\\n,;]+")){if(!line.trim().isEmpty())values.add(phone(line.trim()));}if(values.isEmpty()||values.size()>3)throw new IllegalArgumentException("Save 1 to 3 SOS phone numbers, one per line.");return new ArrayList<>(values);}
 public static boolean validId(String id){return id!=null&&id.matches("[a-zA-Z0-9_-]{8,80}");}
 public static String clean(String text,int max){if(text==null)return "";String s=text.replaceAll("[\\p{Cntrl}]"," ").trim();return s.length()>max?s.substring(0,max):s;}
 public static boolean coolingDown(long now,long last){return last>0&&(now<last||now-last<COOLDOWN_MS);}
}
