const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync(__dirname+'/static/index.html','utf8');
const ids=[...html.matchAll(/id="([^"]+)"/g)].map(m=>m[1]);
assert.equal(ids.length,new Set(ids).size);
const element=()=>({textContent:'',style:{},hidden:false,className:'',children:[],classList:{add(){},remove(){}},replaceChildren(){this.children=[]},append(n){this.children.push(n)},getBoundingClientRect(){return {left:0,top:0,width:640,height:480}}});
const nodes=Object.fromEntries(ids.map(id=>[id,element()]));
let now=1000;const context={document:{getElementById:id=>{assert(nodes[id],id);return nodes[id]},createElement:()=>element()},performance:{now:()=>now},setInterval(){},fetch:()=>new Promise(()=>{})};
vm.createContext(context);vm.runInContext(html.split('<script>')[1].split('</script>')[0],context);
let count=0;
function run(data){context.data=data;vm.runInContext('showActions(data,false)',context)}
const alert={code:'PHONE_USE',severity:'CRITICAL',message:'Put the phone away. Focus on driving.'};
run({running:true,stage:'CRITICAL',face_quality:'TRACKED',active_alerts:[alert],driving:{turns_10s:0,mouth_cycles_60s:0}});
assert.equal(nodes.actionPopup.hidden,false);assert.equal(nodes.actionPopup.className,'urgent');assert.equal(nodes.popupMessage.textContent,alert.message);count++;
assert.equal(nodes.faceMessage.textContent,'Face is visible.');count++;
run({running:false});assert(nodes.actionPopup.hidden);count++;
run({running:true,stage:'CALIBRATING',calibrating:true,active_alerts:[alert]});assert(nodes.actionPopup.hidden);count++;
context.data={running:true,stage:'CRITICAL',active_alerts:[alert]};vm.runInContext('showActions(data,true)',context);assert(nodes.actionPopup.hidden);count++;
run({running:true,stage:'UNAVAILABLE',active_alerts:[alert]});assert(nodes.actionPopup.hidden);count++;
run({running:true,stage:'NORMAL',driving:{alerts:[],status:'No action warning',turns_10s:2,mouth_cycles_60s:5},signals:{hands_visible:1,hands_in_wheel:1},wheel_area:[.2,.5,.8,.9]});assert(nodes.actionCounts.textContent.includes('Blinks: 0'));assert(nodes.handsState.textContent.includes('Hands visible: 1'));count++;
vm.runInContext("audio={state:'running',currentTime:0,destination:{},createOscillator(){return {type:'',frequency:{setValueAtTime(){}},connect(){},start(){},stop(){}}},createGain(){return {gain:{setValueAtTime(){},linearRampToValueAtTime(){}},connect(){}}}};warningTone(true)",context);assert.equal(vm.runInContext('sounding.size',context),4);count++;
vm.runInContext('sounding.clear();warningTone(false)',context);assert.equal(vm.runInContext('sounding.size',context),2);count++;
vm.runInContext("sounding.clear();audio.state='suspended';warningTone(true)",context);assert.equal(vm.runInContext('sounding.size',context),0);count++;
run({running:true,stage:'UNAVAILABLE',active_alerts:[{...alert,object_only:true}]});
assert.equal(nodes.actionPopup.hidden,false);
assert.equal(nodes.popupTitle.textContent,'SMARTPHONE · CRITICAL');
assert.equal(nodes.rowAlerts.hidden,false);
count++;
run({running:true,stage:'CRITICAL',active_alerts:[
 {code:'HANDS_RAISED',severity:'CRITICAL',message:'Both hands raised.'},
 {code:'CHEST',severity:'CRITICAL',message:'Hand near chest.'}]});
assert.equal(nodes.popupTitle.textContent,'Both hands raised');
assert.equal(nodes.popupExtras.textContent,'Hand near chest.');
count++;
run({running:true,stage:'ADVISORY',face_quality:'TRACKED',active_alerts:[{code:'FACE_ADVISORY',severity:'ADVISORY',message:'Sustained mouth opening / possible yawn'}]});
assert.equal(nodes.popupTitle.textContent,'TAKE A REST');assert.equal(nodes.actionPopup.hidden,false);count++;
now=4100;run({running:true,stage:'ADVISORY',face_quality:'TRACKED',active_alerts:[{code:'FACE_ADVISORY',severity:'ADVISORY',message:'Sustained mouth opening / possible yawn'}]});assert.equal(nodes.actionPopup.hidden,true);count++;
run({running:true,stage:'UNAVAILABLE',active_alerts:[{code:'SMOKING',severity:'WARNING',object_only:true,message:'Possible smoke'}]});
assert.equal(nodes.popupTitle.textContent,'SMOKE REMINDER');assert.equal(nodes.actionPopup.hidden,false);count++;
run({running:true,stage:'CALIBRATING',calibrating:true,active_alerts:[{code:'FIRE_HAZARD',severity:'CRITICAL',object_only:true,message:'Possible fire'}]});
assert.equal(nodes.popupTitle.textContent,'FIRE WARNING');assert.equal(nodes.actionPopup.hidden,false);count++;
console.log(count+' popup, status, region-coordinate and sound scheduling checks passed');

run({running:true,stage:'UNAVAILABLE',scene_hazards:{smoke:true,fire:true},active_alerts:[
 {code:'SMOKING',severity:'WARNING',object_only:true,message:'Possible smoke'},
 {code:'FIRE_HAZARD',severity:'CRITICAL',object_only:true,message:'Possible fire'}]});
assert(!nodes.fireDetectorPopup.hidden);assert(!nodes.smokeDetectorPopup.hidden);
assert.equal(nodes.fireDetectorMessage.textContent,'Possible fire');assert.equal(nodes.smokeDetectorMessage.textContent,'Possible smoke');
run({running:false});assert(nodes.fireDetectorPopup.hidden);assert(nodes.smokeDetectorPopup.hidden);
console.log('Independent simultaneous fire/smoke popup checks passed');
run({running:true,stage:'UNAVAILABLE',active_alerts:[{code:'SINGLE_EARBUD',severity:'WARNING',object_only:true,message:'AirPod / earbud detected'}]});
assert(!nodes.earbudDetectorPopup.hidden);assert.equal(nodes.popupTitle.textContent,'AIRPOD / EARBUD DETECTED');
run({running:false});assert(nodes.earbudDetectorPopup.hidden);
console.log('Single earbud independent popup and clear checks passed');
