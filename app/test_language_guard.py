import json
import unittest
from language_guard import ensure_language, matches


def draft(head, body):
    return {'headline':{'text':head,'evidence':['a']},
            'sentences':[{'text':body,'evidence':['b']}]}


class LanguageGuardTests(unittest.TestCase):
    def test_mixed_copy(self):
        self.assertFalse(matches(draft('Water conservation','मंत्री यांनी सांगितले.'),'en'))
        self.assertFalse(matches(draft('पानी की बचत','कामांना प्राधान्य द्यावे.'),'hi'))
        self.assertTrue(matches(draft('पानी की बचत','मंत्री ने किसानों से बात की।'),'hi'))
        self.assertFalse(matches(draft('Farmers ke liye news','Shetkaryanni abhyas karava.'),'hinglish'))
        self.assertFalse(matches(draft('इজराएल','मंत्र्यांनी माहिती दिली.'),'mr'))

    def test_retry_and_evidence(self):
        source={'draft':draft('मदत','मदत जाहीर केली.'),'status':'pending'}
        answers=iter(['["Wrong length"]',json.dumps(['Relief announced','The minister announced aid.'])])
        fixed=ensure_language(source,'en',lambda *_:(next(answers),{}))
        self.assertEqual(fixed['draft']['sentences'][0]['evidence'],['b'])
        self.assertEqual(fixed['draft']['headline']['evidence'],['a'])
        self.assertTrue(matches(fixed['draft'],'en'))
        with self.assertRaises(ValueError):
            ensure_language(source,'en',lambda *_:('["मदत","मदत जाहीर केली."]',{}))

    def test_long_latin_company_names_in_hindi(self):
        self.assertTrue(matches(draft('सिंगापुर की खबर',
            'सिंगापुर ने कथित Nvidia चिप तस्करी मामले में Megaspeed पर आरोप लगाए।'),'hi'))
        self.assertFalse(matches(draft('सिंगापुर की खबर',
            'Singapore ने Nvidia chip smuggling मामले में Megaspeed पर charges लगाए।'),'hi'))
