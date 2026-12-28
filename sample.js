function sample(lang) {
  const stories = [
    [
      "City",
      "harbour.svg",
      [
        "A shorter way home across the bay",
        "The first electric ferry left East Pier at sunrise. For commuters on the old coastal road, the new crossing turns a winding hour on the bus into a twenty-minute sail.",
        "The service starts with six weekday trips. A month of passenger counts will help the city decide whether to add a weekend boat.",
      ],
      [
        "खाड़ी के पार अब घर का रास्ता छोटा",
        "सूर्योदय के साथ पहली इलेक्ट्रिक फेरी पूर्वी घाट से रवाना हुई। तटीय सड़क पर बस से एक घंटे का सफर अब नाव से बीस मिनट में पूरा होगा।",
        "शुरुआत में कामकाजी दिनों में छह फेरे होंगे। एक महीने के यात्री आंकड़ों से तय होगा कि सप्ताहांत में भी सेवा शुरू की जाए या नहीं।",
      ],
      [
        "खाडीपलीकडचा घरचा प्रवास आता कमी वेळात",
        "सूर्योदयाला पूर्व घाटावरून पहिली इलेक्ट्रिक फेरी निघाली. किनारी रस्त्याने बसने तासभर लागणारा प्रवास आता बोटीने वीस मिनिटांत होईल.",
        "सुरुवातीला कामाच्या दिवशी सहा फेऱ्या होतील. महिनाभरातील प्रवासी संख्या पाहून शनिवार आणि रविवारी सेवा सुरू करायची का हे ठरेल.",
      ],
      [
        "Bay ke paar ghar jaana ab aur aasaan",
        "Sunrise par pehli electric ferry East Pier se nikli. Coastal road par bus se ek ghanta lagta tha, ab boat se sirf bees minute lagenge.",
        "Weekdays par chhe trips hongi. Ek mahine ka passenger count dekhkar city weekend service ka faisla karegi.",
      ],
    ],
    [
      "Culture",
      "",
      [
        "Old mill opens its doors to night readers",
        "The former spinning hall is now a library. Students and shift workers can borrow a book or find a quiet desk until midnight.",
      ],
      [
        "पुरानी मिल में आधी रात तक खुली लाइब्रेरी",
        "कताई का पुराना हॉल अब पुस्तकालय है। छात्र और पाली में काम करने वाले लोग आधी रात तक किताबें ले सकते हैं और पढ़ सकते हैं।",
      ],
      [
        "जुन्या गिरणीत मध्यरात्रीपर्यंत वाचनालय",
        "सूत कातण्याच्या जुन्या दालनात आता वाचनालय आहे. विद्यार्थी आणि पाळीत काम करणाऱ्यांना मध्यरात्रीपर्यंत पुस्तके घेता आणि वाचता येतील.",
      ],
      [
        "Purani mill mein ab midnight tak library",
        "Spinning hall ab library ban gaya hai. Students aur shift workers aadhi raat tak books le sakte hain aur shaanti se padh sakte hain.",
      ],
    ],
    [
      "Environment",
      "hills.svg",
      [
        "A hill trail returns after the rains",
        "Volunteers repaired stone steps and marked a detour around a nesting site. The ridge walk reopens on Saturday.",
      ],
      [
        "बारिश के बाद फिर खुलेगी पहाड़ी पगडंडी",
        "स्वयंसेवकों ने सीढ़ियां ठीक कीं और घोंसलों से दूर नया रास्ता दिखाया। रास्ता शनिवार को खुलेगा।",
      ],
      [
        "पावसानंतर डोंगरवाट पुन्हा खुली",
        "स्वयंसेवकांनी पायऱ्या दुरुस्त केल्या आणि घरट्यांपासून दूर पर्यायी वाट दाखवली. शनिवारपासून वाट खुली होईल.",
      ],
      [
        "Baarish ke baad hill trail phir khulega",
        "Volunteers ne steps repair kiye aur nests se door detour mark kiya. Trail Saturday se khulega.",
      ],
    ],
    [
      "Business",
      "",
      [
        "Market traders share a cold store",
        "A cooperative has opened a shared cooling room at the fish market. Sellers pay for each crate they leave overnight.",
      ],
      [
        "बाजार के कारोबारियों के लिए साझा कोल्ड स्टोर",
        "सहकारी समिति ने मछली बाजार में साझा शीत कक्ष खोला है। विक्रेता रात भर रखी हर पेटी का किराया देंगे।",
      ],
      [
        "बाजारात विक्रेत्यांसाठी सामायिक शीतगृह",
        "सहकारी संस्थेने मासळी बाजारात शीतगृह सुरू केले. रात्रभर ठेवलेल्या प्रत्येक पेटीसाठी विक्रेते भाडे देतील.",
      ],
      [
        "Market traders ko mila shared cold store",
        "Cooperative ne fish market mein cooling room khola hai. Sellers raat bhar rakhi har crate ka rent denge.",
      ],
    ],
    [
      "Technology",
      "",
      [
        "Students map the quietest streets",
        "A college team has published a map of traffic noise. Its next survey will cover the roads near two hospitals.",
      ],
      [
        "छात्रों ने बनाया शांत सड़कों का नक्शा",
        "कॉलेज की टीम ने यातायात के शोर का नक्शा जारी किया है। अगला सर्वे दो अस्पतालों के पास होगा।",
      ],
      [
        "विद्यार्थ्यांनी तयार केला शांत रस्त्यांचा नकाशा",
        "महाविद्यालयाच्या चमूने वाहतुकीच्या आवाजाचा नकाशा प्रसिद्ध केला. पुढील सर्वेक्षण दोन रुग्णालयांजवळ होईल.",
      ],
      [
        "Students ne banaya quiet streets ka map",
        "College team ne traffic noise ka map publish kiya. Agla survey do hospitals ke paas hoga.",
      ],
    ],
    [
      "Sports",
      "",
      [
        "Harbour XI win on the last ball",
        "A boundary off the final delivery gave Harbour XI the district cup. The team had needed eleven runs from the last over.",
      ],
      [
        "आखिरी गेंद पर हार्बर इलेवन की जीत",
        "आखिरी गेंद पर चौका लगाकर हार्बर इलेवन ने जिला कप जीता। आखिरी ओवर में टीम को ग्यारह रन चाहिए थे।",
      ],
      [
        "शेवटच्या चेंडूवर हार्बर इलेव्हनचा विजय",
        "शेवटच्या चेंडूवर चौकार मारून हार्बर इलेव्हनने जिल्हा चषक जिंकला. शेवटच्या षटकात संघाला अकरा धावा हव्या होत्या.",
      ],
      [
        "Last ball par Harbour XI ki jeet",
        "Final delivery par boundary se Harbour XI ne district cup jeeta. Last over mein team ko gyarah runs chahiye the.",
      ],
    ],
  ].map(([category, image_url, ...versions], i) => {
    const [headline, ...paragraphs] =
      versions[["en", "hi", "mr", "hinglish"].indexOf(lang)];
    return {
      id: i,
      category,
      image_url,
      headline,
      paragraphs,
      publisher: "JarAI Studio",
      date: "Fictional sample",
    };
  });
  return {
    pages: [
      { number: 1, stories: stories.slice(0, 3) },
      { number: 2, stories: stories.slice(3) },
    ],
  };
}
