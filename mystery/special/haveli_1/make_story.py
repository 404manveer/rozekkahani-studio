import json
N="hm_omega"; R="hm_psi"
# purpose, new, what_is_new, narration [(voice,text)], action, escalates
S=[
("hook","information","बहन की चीख भूतनी की हवेली से आई",[(N,"आधी रात, भूतनी की हवेली से, रघु की बहन की चीख!")],"Haveli at night, one lamp burning in a window; Raghu stops in front of it",None),
("stakes","information","गुड़िया की चप्पल हवेली के बाहर मिली",[(N,"शाम से ग़ायब गुड़िया की चप्पल, यहीं पड़ी थी।")],"Raghu bends down and finds one small slipper",None),
("contrast","visual_change","गाँव उल्टी दिशा में भाग रहा है",[(R,"भाग रघु! भूतनी!"),(N,"सब भागे। सिर्फ़ रघु आगे बढ़ा।")],"Villagers run left in panic, Raghu walks right, towards the haveli",None),
("urgency","obstacle","तेल सिर्फ़ पाँच मिनट का",[(N,"पर लालटेन में, बस पाँच मिनट का तेल था।")],"Close on the lantern, flame shrinking",None),
("build","visual_change","दरवाज़ा बिना छुए खुला",[(N,"तभी दरवाज़ा अपने आप खुला।")],"The haveli door creaks open by itself",None),
("first_reveal","information","सफ़ेद साड़ी वाली भूतनी सामने",[(N,"सामने थी, वही भूतनी!")],"A woman in white, hair over her face, stands in the doorway",None),
("reaction","reaction","रघु काँपता है फिर भी पूछता है",[(R,"कौन हो तुम? मेरी बहन कहाँ है?")],"Raghu trembles but does not run",None),
("clue","information","वह चुप रही और उँगली उठाई",[(N,"वह कुछ नहीं बोली। बस उँगली उठा दी।")],"She stays silent and slowly points",None),
("idea","decision","दादी की बात: भूत की परछाईं नहीं होती",[(N,"दादी कहती थीं, भूत की परछाईं नहीं होती!")],"Raghu's eyes narrow; he looks at his lantern",None),
("proof","consequence","लालटेन उठी तो दीवार पर परछाईं दिखी",[(N,"उसने लालटेन उठाई। और परछाईं दिख गई!")],"Raghu lifts the lantern high; her shadow grows on the wall",None),
("turn","information","वह ज़िंदा इंसान निकली",[(N,"यह तो ज़िंदा इंसान थी!")],"Raghu lowers the lantern, shocked",None),
("second_reveal","visual_change","इशारा पीछे के कुएँ की तरफ़",[(N,"और उँगली रघु पर नहीं, पीछे सूखे कुएँ पर थी!")],"Camera follows her finger, past Raghu, to a dark well",None),
("race","obstacle","लौ बुझ रही है और वह दौड़ा",[(N,"लौ बुझने लगी। रघु दौड़ा!")],"Raghu runs to the well as the light dies",None),
("found","consequence","गुड़िया कुएँ में ज़िंदा मिली",[("girl","भैया! मैं यहाँ हूँ!")],"Gudiya at the bottom of the well, waving both arms",None),
("rescue","visual_change","रस्सी से गुड़िया बाहर",[(N,"आख़िरी लौ में, गुड़िया बाहर आ गई!")],"Raghu pulls the rope hand over hand; Gudiya rises",None),
("final_reveal","information","भूतनी असल में कमला काकी",[(N,"वह कमला काकी थीं, जिन्हें गाँव मरा मानता था।")],"She parts her hair: a kind old face",None),
("explain","information","बोल नहीं सकतीं इसलिए इशारा करती थीं",[(N,"वे बोल नहीं सकती थीं। उनके इशारे को, लोग भूत समझ बैठे।")],"Memory: she points, villagers run away",None),
("lesson","consequence","डर सच को छिपाता है",[(N,"डर ने बीस साल, सच छिपाए रखा।")],"The three walk home together",None),
("cliffhanger","information","हवेली में असली साया है जिसने दीया जलाया",[(N,"पर काकी तो बाहर थीं। फिर अंदर, दीया किसने जलाया?")],"The haveli window lights up; a shape passes behind it, then the REAL ghost's face fills the screen",None)]
st=dict(custom='haveli_1',caption='आधी रात, और हवेली से बहन की चीख... 👻 Part 1/4\nदीया किसने जलाया? अपना अंदाज़ा Comment में लिखिए।\n#DadiKiKahani #HindiKahani #HorrorStory #Mystery',turning_points=[dict(shot=6,what='भूतनी सच में सामने आ गई'),dict(shot=10,what='परछाईं बताती है कि वह ज़िंदा है'),dict(shot=14,what='गुड़िया ज़िंदा मिली'),dict(shot=16,what='भूतनी असल में कमला काकी है')],title="हवेली की भूतनी",beats=dict(
 hook=dict(shot=1,what="बहन की चीख भूतनी की हवेली से"),first_reveal=dict(shot=6,what="भूतनी सच में सामने है"),contrast=dict(shot=3,what="पूरा गाँव भागता है, रघु अकेला आगे बढ़ता है"),
 urgency=dict(shot=4,what="लालटेन में पाँच मिनट का तेल"),proof_action=dict(shot=10,what="लालटेन उठाकर परछाईं देखना"),final_reveal=dict(shot=16,what="भूतनी ही कमला काकी है, जो मदद माँग रही थी"),lesson=dict(shot=18,what="डर सच को छिपा देता है")),
 series=dict(id="haveli",part=1,of=4,parts=[
  dict(part=1,title="हवेली की भूतनी",reveal="भूतनी असल में ज़िंदा कमला काकी है",cliffhanger="काकी बाहर थीं, तो अंदर दीया किसने जलाया?"),
  dict(part=2,title="बीस साल पुराना दीया",reveal="तस्वीर में काकी की खोई बेटी तारा है, जो गुड़िया जैसी दिखती है",cliffhanger="अँधेरे में किसने घर जाने को कहा?"),
  dict(part=3,title="तारा का साया",reveal="तारा का साया बच्चों को उस कुएँ से दूर रखता है",cliffhanger="गुड़िया को धक्का देने वाला कौन था?"),
  dict(part=4,title="मुखिया का सच",reveal="भूतनी की अफ़वाह मुखिया ने फैलाई थी, ताकि कोई कुएँ में छिपा उसका राज़ न देखे")]),
 clue=dict(shot=8,evidence="कुछ नहीं बोली",why="She never speaks and only points, because she cannot speak"),
 shots=[dict(n=i+1,purpose=p,new=nw,what_is_new=w,narration=" ".join(t for _,t in nar),voices=nar,action=a,**({"escalates":e} if e else {})) for i,(p,nw,w,nar,a,e) in enumerate(S)])
json.dump(st,open("story.json","w"),ensure_ascii=False,indent=1)
