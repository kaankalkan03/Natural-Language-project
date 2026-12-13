# Error analysis, Kurmanji → Turkish

Written by `scripts/error_analysis.py`; do not edit by hand. The rules are in that file.

## 1. Weekdays

Sentences in which the Kurmanji source, the Turkish reference and the English original name the same single day. An output is right if it names that day and no other.

| Day | Sentences | Direct | Pivot, saved English | Pivot, Turkish |
|---|---|---|---|---|
| Monday | 8 | 7 | 8 | 7 |
| Tuesday | 4 | 4 | 4 | 4 |
| Wednesday | 3 | 3 | 3 | 3 |
| Thursday | 11 | 2 | 8 | 7 |
| Friday | 27 | 1 | 1 | 1 |
| Saturday | 39 | 37 | 39 | 39 |
| Sunday | 27 | 23 | 24 | 24 |

**Friday is almost always lost, Saturday is not.** What the 27 Friday sentences became:

| Output | Right | Another day | No weekday (for example “today”) | Right, 95% interval |
|---|---|---|---|---|
| Direct | 1 | 9 | 17 | 3.7% [0.7, 18.3] |
| Pivot, saved English | 1 | 13 | 13 | 3.7% [0.7, 18.3] |
| Pivot, Turkish | 1 | 13 | 13 | 3.7% [0.7, 18.3] |

The day is already wrong in the saved English, so the mistake comes from reading Kurmanji and English does not repair it. The interval (Wilson) treats sentences as independent; some come from the same article.

## 2. What happens to the meaning

Round 1 of the LLM judge split each source into units of meaning (1,719 in 296 sentences) and marked them for each translation without knowing the route. Intervals: resampled articles. These marks are the judge's opinion; no Kurmanji reader has checked them.

| Unit | Direct | English pivot | Direct − pivot |
|---|---|---|---|
| kept | 57.9% [55.2, 60.6] | 63.3% [60.1, 66.2] | -5.4% [-8.4, -2.3] |
| wrong | 31.5% [28.9, 34.4] | 28.9% [25.9, 31.9] | 2.7% [-0.3, 5.6] |
| missing | 10.5% [8.9, 12.5] | 7.9% [6.4, 9.4] | 2.7% [0.8, 4.6] |

## 3. Checks by rule, all test items

| Check | Direct | Pivot, saved English | Pivot, Turkish |
|---|---|---|---|
| Numbers kept, of 562 that source and reference share | 539 | 543 | 527 |
| Outputs that repeat the same words at least four times in a row | 7 | 0 | 1 |
| Outputs shorter than half of the reference | 53 | – | 52 |

The saved English of the pivot scores BLEU 22.86 and chrF++ 46.31 against the English original. These values are not comparable with the Turkish scores, because the language is different.

On the 178 judged pairs where all three rounds of the judge chose the same route, sentence chrF++ prefers that route in 118 and the other one in 60. One sentence score is therefore weak evidence of meaning.

## 4. Examples

Chosen by hand from the judged items to show different kinds of error, so they are not a random sample. The comments were drafted with an AI assistant from the English original, the Turkish reference and the judge's notes; no Kurmanji reader has checked them. Two team members reviewed the examples (see `contributions/`), and four comments were completed after that.

**ntrex-0453: pivot better.** The direct route repeats one name until the output limit. Going through English gives a complete sentence.

| | |
|---|---|
| Kurmanji | Berhevkarê vê şanoyê ragihand ku "Kanye West" li vê şanoyê cihê "Ariana Grande" ku bi sebebên hestbarî bernameya xwe taloq kiriye dibe. |
| English original | He replaces singer Ariana Grande on the show who cancelled for "emotional reasons," the show's creator said. |
| Turkish reference | Program yapımcısının söylediğine göre "duygusal nedenlerle" programı iptal eden Ariana Grande'nin yerine programa o çıkacak. |
| Direct | "Kanye West", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana Grande", "Ariana … |
| Pivot, step 1 | The show's co-creator announced that "Kanye West" will take the place of "Ariana Grande" who quit her program for emotional reasons. |
| Pivot, step 2 | Şovun ortak yaratıcısı, "Kanye West", duygusal nedenlerden dolayı programını terk eden "Ariana Grande" nin yerini alacağını duyurdu. |

**ntrex-0825: pivot better.** The source uses “security system” for the immune system. The direct route translates it word by word and turns the patient's body into a corpse (*ceset*); the pivot gets both right. Its cells are “alerted”, though, where the English original says “altering”.

| | |
|---|---|
| Kurmanji | Ev rêbaz derxistina selolên sîstema ewlehiyê ji laşê nexweş pêk tîne ku di labratuarê de tên hişyarkirin |
| English original | Method involves extracting immune cells from a patient, altering them in lab |
| Turkish reference | Yöntem hastalardan bağışıklık hücreleri alıp, laboratuvarda başkalaştırmayı içeriyor |
| Direct | Bu yöntem, hastanın cesedinden laboratuvarda uyarılan güvenlik sisteminin hücrelerini çıkarmayı içerir |
| Pivot, step 1 | This method involves removing immune system cells from the patient's body that are alerted in the lab |
| Pivot, step 2 | Bu yöntem, laboratuvarda uyarılan bağışıklık sisteminin hücrelerini hastanın vücudundan çıkarmayı içerir. |

**ntrex-0308: pivot better.** The direct route reads *pêncşem* (Thursday; *pênc* = five) as “the fifth day”. The pivot keeps the day, but says “Therefore” where the English original has “Before then”.

| | |
|---|---|
| Kurmanji | ber vê yekê, Rengers roja pêncşemê mêvandarê lîma Rapid Vienna di lîga Ewrûpa de ne. |
| English original | Before then, Rangers host Rapid Vienna in the Europa League on Thursday. |
| Turkish reference | Bu karşılaşmadan önce, Rangers perşembe günü Avrupa Ligi maçında Rapid Wien'i ağırlayacak. |
| Direct | Rapid Vienna'nın beşinci günkü Avrupa Liğası'na ev sahipliği yapan Rengers. |
| Pivot, step 1 | Therefore, the Rengers are the host of Rapid Vienna on Thursday in the Europa League. |
| Pivot, step 2 | Bu nedenle, Rapid Vienna'ın Perşembe günü Avrupa Ligi'nde ev sahibi Rengers'lar. |

**ntrex-1855: direct better.** Step 1 turns *pireyan* (bridges) into “pigs”, and step 2 translates the wrong word faithfully. Both routes read *şîn dikin* (mourn) as the colour blue.

| | |
|---|---|
| Kurmanji | Kartpostalên jinên şîn dikin bo pêşîlêgirtina ji xwekuştinên ser pireyan |
| English original | Grieving women post cards to prevent suicides on bridge |
| Turkish reference | Sevdiklerini kaybeden kadınlar köprüdeki intiharları önlemek için kartlar yapıştırıyorlar. |
| Direct | Kadınların kendini öldürmelerinin önlenmesi için mavi kartpostallar |
| Pivot, step 1 | Blue postcards for women to prevent suicide on pigs |
| Pivot, step 2 | Domuzların intiharını önlemek için kadınlara mavi kartlar |

**ntrex-0205: direct better.** The saved English is right (10 inches). Step 2 changes it to 10 centimetres.

| | |
|---|---|
| Kurmanji | Rosa wê li roja duşemê li hinek cihên Meksîkayê heya 10 inchan baranê dakêşîne. |
| English original | Rosa will bring up to 10 inches of rain in parts of Mexico on Monday. |
| Turkish reference | Pazartesi günü Rosa, Meksika'nın bazı bölgelerine 10 inç boyutuna varacak yağmur bırakacak. |
| Direct | Rosa Pazartesi günü Meksika'nın bazı yerlerinde 10 inç kadar yağmur yağacak. |
| Pivot, step 1 | Rosa will rain up to 10 inches on Monday in some parts of Mexico. |
| Pivot, step 2 | Rosa Pazartesi günü Meksika'nın bazı yerlerinde 10 santimetre kadar yağmur yağacak. |

**ntrex-1842: direct better.** *te* is “you” for one person. English “you” does not show this, and step 2 chooses the plural or polite form (*yanınızda*). This follows from the Kurmanji source; the Turkish reference is worded differently and does not show it.

| | |
|---|---|
| Kurmanji | Ez ê zûtirkê bi te re bim. |
| English original | I'll be with you soon. |
| Turkish reference | "Yakında yine birlikte olacağız." |
| Direct | Yakında seninle olacağım. |
| Pivot, step 1 | I will be with you soon. |
| Pivot, step 2 | Yakında yanınızda olacağım. |

**ntrex-1584: both wrong.** *Roja îniyê* is Friday; both routes say Monday. The pivot also drops the earthquake and the tsunami, and the direct route says that they are expected.

| | |
|---|---|
| Kurmanji | Rayedaran got, herî kêm erdhej û sonamiya ku li bajarê Palu yê Endonezyayê roja îniyê hat 384 kes kuşt, li bendê ne. |
| English original | At least 384 people have been killed by a powerful earthquake and tsunami that hit the Indonesian city of Palu on Friday, officials said, with the death toll expected to rise. |
| Turkish reference | Yetkililer, cuma günü şiddetli bir deprem ve tsunami sebebiyle Endonezya'nın Palu şehrinde en az 384 kişinin hayatını kaybettiğini söyledi. Ayrıca, ölü sayısının yükselmesi bekleniyor. |
| Direct | İndonezya'nın Palu şehrinde geçen pazartesi günü 384 kişinin ölümüne yol açan en az bir deprem ve tsunami bekleniyor. |
| Pivot, step 1 | At least 384 people were killed in the Indonesian city of Palu on Monday, officials said. |
| Pivot, step 2 | Yetkililer Pazartesi günü Endonezya'nın Palu şehrinde en az 384 kişinin öldürüldüğünü söyledi. |

**ntrex-1248: both wrong.** *Mayîn* (staying, living) is read as “mining” on both routes.

| | |
|---|---|
| Kurmanji | "Avahiyên kevn hene, gelek darên berê û hemû cihên baş ên mayînê ne. |
| English original | "We've got the old buildings, lots of veteran trees and all the good habitat. |
| Turkish reference | Arazi yöneticisi Thompson, konuyla ilgili olarak şunları söyledi: "Eski binalarımız, çok sayıda eski ağacımız ve güzel bir yaşam alanımız var. |
| Direct | "Eski binalar, birçok eski ağaç ve tüm iyi madencilik yerleri var. |
| Pivot, step 1 | "There are old buildings, many old trees and all the good mining sites. |
| Pivot, step 2 | Eski binalar, eski ağaçlar ve iyi madencilik alanları var. |
