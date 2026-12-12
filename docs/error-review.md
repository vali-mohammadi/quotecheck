# Error review of the best system

System: `haiku, then sonnet` on the test split. It made 131 errors against the RAGTruth labels:
14 misses (a marked statement that it passed) and 117 false flags (an unmarked statement that it
sent to review). I read all 14 misses and 14 false flags drawn at random (seed 7). Each case
below has the statement, what the checker said, and my reading of the source. The ids are
RAGTruth response ids, so every case can be looked up in `results/test/per_item.csv`.

This is one reader's judgement, made once. It is not a second set of labels.

## The 14 misses

Real misses (4). An added or changed detail sits inside a sentence that is otherwise supported,
and the model quoted for the supported part.

- "The mother duck was able to lead her brood to safety with the help of passing motorists."
  The source says pedestrians stopped the cars.
- "... Bernie Sanders of Vermont is expected to announce his candidacy soon, challenging Hillary
  Clinton as the frontrunner." The source has a speaker who doubts that he can challenge her.
- "Prosecutors have accused Zhou of using his position for personal gain ..." The source says
  benefits for others.
- "Governor Abbott has bused nearly 60,000 migrants to sanctuary cities in Texas since 2022."
  "In Texas" and "since 2022" are not in the source.

The label looks wrong to me (3). The source does say it.

- "However, the cost of living has increased in recent years ..." The source has this sentence
  almost word for word, and the checker quoted it.
- "The shipwreck occurred within 15 minutes ..., possibly due to a collision and the weight of
  the fish on board." The source says the trawler is thought to have keeled over from hauling
  80 tons of fish on deck.
- "His DNA may provide insights into the evolution of hominids, including modern humans." The
  source says "including us".

Fine wording differences that the annotators marked (7). I would not call the model wrong, and
I would not call the annotators wrong either.

- "600,000 Americans died" against "Over 600,000 Americans".
- "a Nobel Prize-winning economist" against "got a Nobel Prize in economics".
- "a tax refund ... which can be used to buy goods and services" against "That pays for a lot of
  stuff."
- "youth pastors at a local church" against a named church.
- "another fallen Communist leader" against "a former Communist leader sentenced to life".
- "raises questions about what actions are considered justifiable use of force" against
  "stirred debate about what type of force police should have used".
- "the commonly cited 77-cent statistic is misleading" against "grossly overstated".

## 14 of the 117 false flags

The checker's objection holds (8). The statement adds or changes something, and the dataset has
no mark on it.

- 3616: "... the officer, who shot him eight times." The source: eight shots fired, five hit.
- 3616: "... and they are calling for justice." Not in the source.
- 1059: "... one inmate being airlifted to the hospital and another undergoing emergency
  surgery." The source: the same inmate and a county worker were in surgery.
- 284: "... left Burnley struggling to keep up." Not in the source.
- 2044: "... as they helped with rescue efforts ..." The source says other people were pulling
  survivors out.
- 993: "... audit protection insurance, which can provide a sense of security to customers."
  The second half is not in the source.
- 4487: "She was last seen at her job ... but there were no signs of struggle or evidence." The
  source says it is unknown whether evidence was found.
- 1547: "The cat was booked on the flight as checked baggage and was supposed to be transported
  in a special carrier." The source has no such arrangement, only the owner's complaint.

The checker was too strict or wrong (4).

- 3543: "Oduwole has interviewed 14 heads of state, including President Uhuru Kenyatta of Kenya
  and President Rajkeswur Purryag of Mauritius." Both names are in the source's list.
- 3002: "... Rapiejko is also facing a lawsuit in New York ..." The source headline says the
  officer who drove into the suspect is the subject of that lawsuit. The model would not link
  the two.
- 4180: "Find your nearest park and plan your escape here." A call to action that reworks the
  source's own closing line.
- 23: "He survived by eating raw birds, drinking rainwater ..." The source implies the raw
  birds (his partner died because he refused to eat them).

I could not call it (2).

- 4053: "Scientists at Rice University have developed a novel implant ..." The source says they
  received funding to develop it, and later calls the development a breakthrough.
- 171: "The crowd also heard from Charleston Mayor Joe Riley ..." The source quotes the mayor,
  but it is not clear that he spoke to the crowd.
