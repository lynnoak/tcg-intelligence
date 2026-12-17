# V1 knowledge guide

## Implemented card and set adoption metrics
The six implemented single-cohort metrics are Card Inclusion Rate, Total Copies Used, Mean Copies per Including Deck, Set Penetration Rate, Set Usage Share and Top-5 Card Concentration. The first three describe a printing. The last three describe a set. Growth contributions explain changes in usage share separately. Historical KPI proposals such as catalog utilization and release-relative adoption velocity are outside this supported list. Price integration is deferred.

## Set penetration rate versus usage share
Penetration counts distinct eligible decks containing any printing from the set divided by all eligible set-assessable decks. Usage share counts copies from that set divided by all eligible copies with known set attribution. Each deck counts once for penetration even when it contains many copies. Total copies can increase while usage share decreases if the overall attributed copy count grows faster.

## Dataset limitations and decklist coverage
Decklist availability describes how many standings have lists. Eligibility further requires valid, complete quantities and the expected deck size. Disclose missing lists and attribution gaps because excluded decks can bias observed adoption. The real portfolio sample covers selected Top-64 standings and cannot represent all players. The AI demonstration uses synthetic fiction-2 only. Unknown tournament completion stays unknown.

## Competitive adoption and retail demand
Competitive card adoption measures observed deck composition. It cannot establish actual retail demand, inventory needs, ownership or sales volumes. Synthetic examples demonstrate methods only.

## Forecast selection in fiction-2
The three-week moving average and Ridge Regression were candidates. Last Value was selected for both usage share and penetration. The baseline with lower development MAE wins, with ties favoring Last Value. Ridge won zero development weeks against Last Value and needed two wins in three weeks, at least 5% lower MAE and no higher RMSE. Two holdout weeks cannot establish statistical significance.

## Supported analytical questions
Use Data Analysis for fictional weekly adoption, printing rankings, growth contributions, frozen forecasts and historical anomaly assessments. Knowledge Assistant explains methodology only. Neither mode provides current prices or sales figures. In Data Analysis a card name selects observed printings by game, set code and exact collector number. Ask to compare all versions for up to five separate observations. Never add inclusion rates across printings. Latest printing uses the expansion release date as a proxy and requires complete dates and a unique latest match.
