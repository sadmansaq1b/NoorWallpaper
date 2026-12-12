"""Builds content.json. Arabic Quran text is pulled from quran.json
(Uthmani text, The Noble Qur'an Encyclopedia / quranenc.com, via the
quran-json package) by reference and word range, never typed by hand.

Segment = (surah, ayah, start_word, end_word_exclusive) ; None = whole ayah.
English meanings are plain renderings written for this project.
"""
import json, re

Q = json.load(open("quran.json", encoding="utf-8"))
NAMES = {c["id"]: c["transliteration"] for c in Q}
WAQF = "ۖۗۘۙۚۛۜ۞"  # pause marks + rub' el hizb


def words(s, a):
    return Q[s - 1]["verses"][a - 1]["text"].split(" ")


def seg_text(seg):
    s, a, st, en = (list(seg) + [None, None])[:4]
    w = words(s, a)[st:en]
    w[0] = w[0].lstrip(WAQF)
    if en is not None:  # cut mid-ayah: drop a dangling pause mark
        w[-1] = w[-1].rstrip(WAQF)
    return " ".join(w)


def ref_label(segs):
    s = segs[0][0]
    ayat = sorted({x[1] for x in segs})
    rng = f"{ayat[0]}" if len(ayat) == 1 else f"{ayat[0]}–{ayat[-1]}"
    partial = any(len(x) > 2 and (x[2] or x[3] is not None) for x in segs)
    return f"Surah {NAMES[s]} {s}:{rng}" + (" (part)" if partial else "")


# ── AYAT ─────────────────────────────────────────────────────────────
# tags: moods = anxious sad angry lonely unmotivated overwhelmed rizq grateful hopeful driven
#       occasions = friday mon_thu ayyam_bid ramadan last_ten shawwal eid_fitr dhul_hijjah_10
#                   arafah eid_adha muharram ashura rajab shaban sacred_month
#       general = shown on ordinary days
AYAT = [
    ([(94, 5), (94, 6)], "So surely with hardship comes ease. Surely with hardship comes ease.",
     ["anxious", "overwhelmed", "sad", "hopeful", "general"]),
    ([(94, 7), (94, 8)], "So when you are free, keep striving, and turn to your Lord with longing.",
     ["driven", "unmotivated", "general"]),
    ([(2, 286, 0, 6)], "Allah does not burden a soul beyond what it can bear.",
     ["overwhelmed", "anxious", "general"]),
    ([(65, 2, 24, None), (65, 3, 0, 11)],
     "Whoever is mindful of Allah, He makes a way out for him, and provides for him from where he never expected. Whoever relies on Allah, He is enough for him.",
     ["rizq", "anxious", "hopeful", "general"]),
    ([(13, 28, 6, None)], "Truly, in the remembrance of Allah do hearts find rest.",
     ["anxious", "sad", "overwhelmed", "general"]),
    ([(39, 53, 0, 11)], "Say: O My servants who have wronged themselves, do not despair of the mercy of Allah.",
     ["sad", "hopeful", "general"]),
    ([(2, 152)], "So remember Me; I will remember you. Be grateful to Me, and do not be ungrateful.",
     ["grateful", "lonely", "general"]),
    ([(3, 139)], "Do not lose heart and do not grieve, for you will be uppermost if you are believers.",
     ["sad", "unmotivated", "hopeful"]),
    ([(12, 87, 6, 11)], "And do not lose hope in the relief that comes from Allah.",
     ["sad", "hopeful", "anxious"]),
    ([(93, 3), (93, 4), (93, 5)],
     "Your Lord has not abandoned you, nor is He displeased. The Hereafter is better for you than this first life, and your Lord will give you, and you will be content.",
     ["sad", "lonely", "hopeful"]),
    ([(2, 153)], "O you who believe, seek help through patience and prayer. Allah is with those who are patient.",
     ["overwhelmed", "anxious", "general"]),
    ([(2, 45, 0, 3)], "And seek help through patience and prayer.",
     ["overwhelmed", "sad"]),
    ([(29, 69)], "Those who strive for Us, We will surely guide them to Our ways. Allah is with those who do good.",
     ["driven", "unmotivated", "general"]),
    ([(53, 39)], "A person gets nothing except what he strives for.",
     ["driven", "unmotivated", "general"]),
    ([(13, 11, 11, 21)], "Allah does not change the condition of a people until they change what is within themselves.",
     ["driven", "unmotivated"]),
    ([(3, 159, 21, None)], "Once you have decided, put your trust in Allah. Allah loves those who trust in Him.",
     ["driven", "anxious"]),
    ([(9, 51, 0, 10)], "Say: Nothing will ever befall us except what Allah has written for us. He is our Protector.",
     ["anxious", "rizq"]),
    ([(3, 173, 13, None)], "Allah is sufficient for us, and He is the best One to rely on.",
     ["anxious", "overwhelmed", "rizq"]),
    ([(2, 216, 6, 13)], "Perhaps you dislike something while it is good for you.",
     ["sad", "hopeful"]),
    ([(14, 7, 3, 6)], "If you are grateful, I will surely give you more.",
     ["grateful", "rizq", "general"]),
    ([(16, 18, 0, 6)], "If you tried to count the blessings of Allah, you could never number them.",
     ["grateful", "general"]),
    ([(55, 13)], "So which of the favours of your Lord will you deny?",
     ["grateful"]),
    ([(20, 25, 1, None), (20, 26), (20, 27), (20, 28)],
     "My Lord, expand my chest for me, make my task easy for me, and untie the knot from my tongue, so they understand what I say.",
     ["overwhelmed", "anxious", "driven"]),
    ([(21, 87, 14, None)], "There is no god but You. Glory be to You. I have truly been among the wrongdoers.",
     ["anxious", "sad", "overwhelmed"]),
    ([(50, 16, 8, None)], "And We are closer to him than his jugular vein.",
     ["lonely", "general"]),
    ([(2, 186, 0, 11)], "When My servants ask you about Me, I am near. I answer the call of the caller when he calls on Me.",
     ["lonely", "hopeful", "ramadan", "last_ten"]),
    ([(9, 40, 18, 23)], "Do not grieve; Allah is with us.",
     ["lonely", "sad", "anxious"]),
    ([(20, 46)], "He said: Do not fear. I am with you both, hearing and seeing.",
     ["anxious", "lonely"]),
    ([(57, 4, 27, 32)], "And He is with you wherever you are.",
     ["lonely"]),
    ([(15, 97), (15, 98)],
     "We know your chest tightens because of what they say. So glorify your Lord with His praise and be among those who prostrate.",
     ["sad", "angry"]),
    ([(3, 134, 5, None)], "Those who hold back their anger and pardon people. Allah loves those who do good.",
     ["angry"]),
    ([(41, 34, 5, None)], "Repel evil with what is better, and the one with whom you had enmity becomes like a close friend.",
     ["angry"]),
    ([(42, 43)], "Whoever is patient and forgives, that is truly a matter of great resolve.",
     ["angry"]),
    ([(7, 199)], "Hold to forgiveness, command what is right, and turn away from the ignorant.",
     ["angry"]),
    ([(11, 6, 0, 9)], "There is no creature on earth whose provision is not upon Allah.",
     ["rizq"]),
    ([(51, 22)], "And in the heaven is your provision, and whatever you are promised.",
     ["rizq"]),
    ([(62, 10)],
     "When the prayer is over, spread through the land, seek the bounty of Allah, and remember Allah often so you may succeed.",
     ["friday", "rizq", "driven"]),
    ([(62, 9, 0, 15)],
     "O you who believe, when the call to prayer is made on Friday, hasten to the remembrance of Allah and leave off trade.",
     ["friday"]),
    ([(18, 10, 6, None)], "Our Lord, grant us mercy from Yourself and set our affair on the right course.",
     ["friday", "overwhelmed", "anxious"]),
    ([(18, 46)],
     "Wealth and children are the adornment of this worldly life, but lasting good deeds are better with your Lord in reward and better in hope.",
     ["friday", "general"]),
    ([(33, 56)],
     "Allah and His angels send blessings upon the Prophet. O you who believe, send blessings upon him and greet him with peace.",
     ["friday"]),
    ([(2, 183)],
     "O you who believe, fasting is prescribed for you as it was prescribed for those before you, so that you may attain taqwa.",
     ["ramadan", "mon_thu", "ayyam_bid"]),
    ([(2, 185, 0, 8)], "The month of Ramadan, in which the Quran was sent down as guidance for people.",
     ["ramadan"]),
    ([(2, 185, 27, 35)], "Allah wants ease for you, and does not want hardship for you.",
     ["ramadan", "overwhelmed"]),
    ([(2, 185, 35, None)], "So complete the count, and proclaim Allah's greatness for guiding you, so that you may be grateful.",
     ["eid_fitr"]),
    ([(97, 1), (97, 2), (97, 3)],
     "We sent it down on the Night of Decree. And what will make you know what the Night of Decree is? The Night of Decree is better than a thousand months.",
     ["last_ten"]),
    ([(87, 14), (87, 15)], "Successful is the one who purifies himself, remembers the name of his Lord, and prays.",
     ["eid_fitr", "shawwal"]),
    ([(89, 1), (89, 2)], "By the dawn, and by the ten nights.",
     ["dhul_hijjah_10"]),
    ([(22, 27, 0, 6)], "And proclaim the Hajj among people; they will come to you on foot.",
     ["dhul_hijjah_10"]),
    ([(2, 197, 21, 26)], "And take provision, but the best provision is taqwa.",
     ["dhul_hijjah_10", "general"]),
    ([(5, 3, 39, 50)],
     "Today I have perfected your religion for you, completed My favour upon you, and chosen Islam as your way of life.",
     ["arafah"]),
    ([(22, 37, 0, 10)], "Neither their meat nor their blood reaches Allah. What reaches Him is your taqwa.",
     ["eid_adha"]),
    ([(108, 1), (108, 2)], "Indeed, We have given you al-Kawthar. So pray to your Lord and sacrifice.",
     ["eid_adha"]),
    ([(9, 36, 15, 25)],
     "Four of them are sacred. That is the upright way, so do not wrong yourselves during them.",
     ["sacred_month", "rajab", "muharram"]),
    ([(26, 62)], "He said: Never! My Lord is with me; He will guide me.",
     ["ashura", "muharram", "anxious"]),
    ([(103, 1), (103, 2), (103, 3)],
     "By time, mankind is surely in loss, except those who believe, do good, and urge one another to truth and to patience.",
     ["driven", "general", "unmotivated"]),
    ([(67, 2, 0, 8)], "He created death and life to test which of you is best in deeds.",
     ["driven", "general"]),
    ([(39, 10, 15, None)], "Only the patient will be given their reward without measure.",
     ["overwhelmed", "sad"]),
    ([(9, 105, 0, 7)], "And say: Work, for Allah will see your work, and so will His Messenger and the believers.",
     ["driven", "unmotivated"]),
    ([(20, 114, 13, None)], "And say: My Lord, increase me in knowledge.",
     ["driven", "general"]),
    ([(2, 201, 3, None)], "Our Lord, give us good in this world and good in the Hereafter, and protect us from the punishment of the Fire.",
     ["hopeful", "general", "arafah", "dhul_hijjah_10"]),
]

# ── HADITH ───────────────────────────────────────────────────────────
# Well-known narrations, conveyed in plain English. References follow
# common sunnah.com numbering. VERIFY with a teacher before relying on them.
HADITH = [
    ("Actions are only by intentions, and each person will have only what they intended.",
     "Sahih al-Bukhari 1; Sahih Muslim 1907", ["driven", "general"]),
    ("The strong believer is better and more beloved to Allah than the weak believer, and there is good in both. Strive for what benefits you, seek Allah's help, and do not give up.",
     "Sahih Muslim 2664", ["driven", "unmotivated", "general"]),
    ("How wonderful is the affair of the believer: all of it is good. If good comes to him he is grateful, and that is good for him. If hardship comes to him he is patient, and that is good for him.",
     "Sahih Muslim 2999", ["sad", "grateful", "overwhelmed", "general"]),
    ("No fatigue, illness, worry, grief, harm or distress befalls a Muslim, not even a thorn that pricks him, except that Allah removes some of his sins because of it.",
     "Sahih al-Bukhari 5641; Sahih Muslim 2573", ["sad", "overwhelmed", "anxious"]),
    ("If you relied on Allah as He truly deserves, He would provide for you as He provides for the birds: they leave hungry in the morning and return full in the evening.",
     "Jami' at-Tirmidhi 2344", ["rizq", "anxious"]),
    ("A man asked: Should I tie my camel and rely on Allah, or leave it untied and rely on Allah? He ﷺ said: Tie it, and rely on Allah.",
     "Jami' at-Tirmidhi 2517", ["driven", "rizq", "anxious"]),
    ("No soul will die until it has received its full provision, so be mindful of Allah and be moderate in seeking it.",
     "Sunan Ibn Majah 2144", ["rizq", "anxious"]),
    ("The truthful, trustworthy merchant will be with the Prophets, the truthful, and the martyrs.",
     "Jami' at-Tirmidhi 1209", ["rizq", "driven"]),
    ("Allah loves that when one of you does a job, he does it with excellence.",
     "al-Bayhaqi, Shu'ab al-Iman; Sahih al-Jami' 1880", ["driven", "general"]),
    ("The strong one is not the one who overpowers others. The strong one is the one who controls himself when angry.",
     "Sahih al-Bukhari 6114; Sahih Muslim 2609", ["angry"]),
    ("A man said: Advise me. He ﷺ said: Do not get angry. The man repeated his request several times, and each time he said: Do not get angry.",
     "Sahih al-Bukhari 6116", ["angry"]),
    ("If one of you becomes angry while standing, let him sit down. If the anger leaves him, good; otherwise let him lie down.",
     "Sunan Abi Dawud 4782", ["angry"]),
    ("Allah does not look at your appearance or your wealth, but He looks at your hearts and your deeds.",
     "Sahih Muslim 2564", ["general", "sad"]),
    ("The most beloved deeds to Allah are the most consistent, even if they are small.",
     "Sahih al-Bukhari 6464; Sahih Muslim 783", ["unmotivated", "overwhelmed", "driven", "general"]),
    ("This religion is easy. No one overburdens himself in religion except that it overwhelms him. So aim for what is right, stay close to it, and receive glad tidings.",
     "Sahih al-Bukhari 39", ["overwhelmed", "unmotivated"]),
    ("Take advantage of five before five: your youth before old age, your health before sickness, your wealth before poverty, your free time before you are busy, and your life before death.",
     "al-Hakim, al-Mustadrak 7846", ["driven", "unmotivated", "general"]),
    ("There are two blessings that many people lose out on: health and free time.",
     "Sahih al-Bukhari 6412", ["unmotivated", "grateful"]),
    ("Allah says: I am as My servant thinks of Me, and I am with him when he remembers Me.",
     "Sahih al-Bukhari 7405; Sahih Muslim 2675", ["hopeful", "lonely", "anxious", "general"]),
    ("Be mindful of Allah and He will protect you. If the whole nation gathered to benefit you, they could only benefit you with what Allah has already written for you. The pens have been lifted and the pages have dried.",
     "Jami' at-Tirmidhi 2516", ["anxious", "rizq"]),
    ("The Prophet ﷺ used to say: O Allah, I seek refuge in You from worry and grief, from helplessness and laziness, from cowardice and miserliness, from being overcome by debt and overpowered by men.",
     "Sahih al-Bukhari 6369", ["anxious", "unmotivated", "sad", "rizq"]),
    ("The supplication of Dhun-Nun (Yunus) in the belly of the whale: There is no god but You, glory be to You, I have been among the wrongdoers. No Muslim calls on Allah with it for anything except that He answers him.",
     "Jami' at-Tirmidhi 3505", ["anxious", "sad", "overwhelmed"]),
    ("Be in this world as though you were a stranger or a traveller.",
     "Sahih al-Bukhari 6416", ["lonely", "general"]),
    ("Our Lord descends every night to the lowest heaven when the last third of the night remains, and says: Who is calling on Me, that I may answer him? Who is asking of Me, that I may give him?",
     "Sahih al-Bukhari 1145; Sahih Muslim 758", ["lonely", "hopeful", "anxious"]),
    ("Whoever among you wakes up secure in his home, healthy in his body, with food for his day, it is as if the whole world has been gathered for him.",
     "Jami' at-Tirmidhi 2346", ["grateful", "rizq"]),
    ("Look at those below you and do not look at those above you, for that is more likely to keep you from belittling Allah's blessings upon you.",
     "Sahih Muslim 2963", ["grateful", "sad"]),
    ("Whoever does not thank people has not thanked Allah.",
     "Sunan Abi Dawud 4811", ["grateful"]),
    ("Do not belittle any good deed, even meeting your brother with a cheerful face.",
     "Sahih Muslim 2626", ["general", "lonely"]),
    ("Your smile in the face of your brother is charity.",
     "Jami' at-Tirmidhi 1956", ["lonely", "general"]),
    ("Allah stretches out His hand at night to accept the repentance of the one who sinned during the day, and stretches out His hand during the day to accept the repentance of the one who sinned at night.",
     "Sahih Muslim 2759", ["hopeful", "sad"]),
    ("Every son of Adam makes mistakes, and the best of those who make mistakes are those who repent.",
     "Jami' at-Tirmidhi 2499", ["hopeful", "sad"]),
    ("Whoever takes a path seeking knowledge, Allah makes easy for him a path to Paradise.",
     "Sahih Muslim 2699", ["driven", "general"]),
    ("Whoever reads Surah al-Kahf on Friday, a light will shine for him between the two Fridays.",
     "al-Hakim; Sahih al-Jami' 6470", ["friday"]),
    ("The best of your days is Friday, so send abundant blessings upon me on that day, for your blessings are presented to me.",
     "Sunan Abi Dawud 1047", ["friday"]),
    ("On Friday there is an hour in which no Muslim stands in prayer asking Allah for something, except that He gives it to him.",
     "Sahih al-Bukhari 935; Sahih Muslim 852", ["friday", "hopeful"]),
    ("Deeds are presented on Monday and Thursday, and I love that my deeds are presented while I am fasting.",
     "Jami' at-Tirmidhi 747", ["mon_thu"]),
    ("Fast three days of every month, for each good deed is rewarded tenfold, and that is like fasting a lifetime.",
     "Sahih al-Bukhari 1979", ["ayyam_bid"]),
    ("If you fast any days of the month, then fast the thirteenth, fourteenth and fifteenth.",
     "Jami' at-Tirmidhi 761", ["ayyam_bid"]),
    ("Whoever fasts Ramadan out of faith and hoping for reward, his past sins are forgiven.",
     "Sahih al-Bukhari 38; Sahih Muslim 760", ["ramadan"]),
    ("Seek Laylat al-Qadr in the odd nights of the last ten nights of Ramadan.",
     "Sahih al-Bukhari 2017", ["last_ten"]),
    ("Whoever stands in prayer on Laylat al-Qadr out of faith and hoping for reward, his past sins are forgiven.",
     "Sahih al-Bukhari 1901", ["last_ten"]),
    ("Whoever fasts Ramadan and then follows it with six days of Shawwal, it is as if he fasted a lifetime.",
     "Sahih Muslim 1164", ["shawwal", "eid_fitr"]),
    ("No good deeds done on other days are better than those done in these days, meaning the first ten days of Dhul Hijjah.",
     "Sahih al-Bukhari 969", ["dhul_hijjah_10"]),
    ("When the ten days begin and one of you intends to sacrifice, let him not cut anything from his hair or nails.",
     "Sahih Muslim 1977", ["dhul_hijjah_10"]),
    ("Fasting the Day of Arafah, I hope from Allah, expiates the sins of the year before it and the year after it.",
     "Sahih Muslim 1162", ["arafah"]),
    ("The best fasting after Ramadan is in Allah's month, al-Muharram.",
     "Sahih Muslim 1163", ["muharram"]),
    ("Fasting the Day of Ashura, I hope from Allah, expiates the sins of the year before it.",
     "Sahih Muslim 1162", ["ashura", "muharram"]),
    ("I never saw the Messenger of Allah ﷺ fast more in any month than he did in Sha'ban.",
     "Sahih al-Bukhari 1969", ["shaban"]),
    ("Time has come back to how it was on the day Allah created the heavens and the earth. The year is twelve months, four of which are sacred: Dhul Qa'dah, Dhul Hijjah, Muharram, and Rajab.",
     "Sahih al-Bukhari 4662", ["sacred_month", "rajab"]),
    ("The best of you are those who are best to their families.",
     "Jami' at-Tirmidhi 3895", ["general", "lonely"]),
]


def build():
    out = {"ayat": [], "hadith": []}
    for i, (segs, meaning, tags) in enumerate(AYAT):
        segs = [tuple(s) for s in segs]
        out["ayat"].append({
            "id": f"a{i+1:02d}",
            "arabic": " ".join(seg_text(s) for s in segs),
            "meaning": meaning,
            "ref": ref_label(segs),
            "tags": tags,
        })
    for i, (text, ref, tags) in enumerate(HADITH):
        out["hadith"].append({"id": f"h{i+1:02d}", "text": text, "ref": ref, "tags": tags})
    json.dump(out, open("content.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return out


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252 and choke on Arabic
    o = build()
    for a in o["ayat"]:
        print(a["id"], a["ref"], "|", a["arabic"])
    print(len(o["ayat"]), "ayat,", len(o["hadith"]), "hadith")
    from collections import Counter
    c = Counter(t for k in ("ayat", "hadith") for x in o[k] for t in x["tags"])
    print(sorted(c.items()))
