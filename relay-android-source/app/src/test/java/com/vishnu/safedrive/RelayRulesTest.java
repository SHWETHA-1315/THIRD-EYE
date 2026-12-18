package com.vishnu.safedrive;
import org.junit.Test;
import static org.junit.Assert.*;
public class RelayRulesTest {
 @Test public void numbersNormalizedAndDeduplicated(){assertEquals(1,RelayRules.contacts("+91 98765 43210\n+919876543210").size());}
 @Test(expected=IllegalArgumentException.class)public void rejectsMissingCountryCode(){RelayRules.contacts("9876543210");}
 @Test(expected=IllegalArgumentException.class)public void rejectsMoreThanThree(){RelayRules.contacts("+919876543210\n+919876543211\n+919876543212\n+919876543213");}
 @Test public void boundedAlertAndNoControlCharacters(){assertEquals("sleep now",RelayRules.clean("sleep\nnow",50));assertEquals(3,RelayRules.clean("abcdef",3).length());}
 @Test public void idsCannotInjectLogOrPreferenceKeys(){assertTrue(RelayRules.validId("01234567-abcd"));assertFalse(RelayRules.validId("bad\nid"));assertFalse(RelayRules.validId("../../event_bad"));}
 @Test public void cooldownAndClockRollback(){assertTrue(RelayRules.coolingDown(2000,1000));assertTrue(RelayRules.coolingDown(100,1000));assertFalse(RelayRules.coolingDown(61000,1000));assertFalse(RelayRules.coolingDown(1000,0));}
}
