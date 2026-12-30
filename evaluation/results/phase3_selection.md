# Phase 3 retrieval selection measurements

Both cohorts use the frozen indexed corpus. Each table stands on its own. RW enables conditional rewriting, RRF uses k = 60, and CE applies MiniLM to the full fused pool. Application defaults were unchanged.

Candidate recall uses the complete pool before the final cutoff. For CE the same IDs are retained through scoring. MRR stops at rank 10. Evidence F1 combines macro evidence precision and recall at each cutoff. Warm columns are total retrieval milliseconds including optional preparation and reranking. Each cold value is a single depth-20 first call, shown once per method. The three warm rankings per question must agree for a trial to complete.

## Frozen pilot

[Raw results](pilot_v1_selection.json) / 6 eligible questions / three warm passes per depth.

| Method | Depth | Candidate R | R1 | R3 | R5 | R10 | P5 | MRR | NDCG5 | NDCG10 | F1@5 | F1@10 | P50 | P95 | Cold ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Dense | 10 | 0.7500 | 0.2500 | 0.3333 | 0.5833 | 0.7500 | 0.1667 | 0.4514 | 0.4357 | 0.4883 | 0.2593 | 0.1765 | 61.0 | 68.1 | – |
| Dense | 20 | 0.8333 | 0.2500 | 0.3333 | 0.5833 | 0.7500 | 0.1667 | 0.4514 | 0.4357 | 0.4883 | 0.2593 | 0.1765 | 72.0 | 84.6 | 50146.5 |
| Dense | 30 | 1.0000 | 0.2500 | 0.3333 | 0.5833 | 0.7500 | 0.1667 | 0.4514 | 0.4357 | 0.4883 | 0.2593 | 0.1765 | 62.2 | 70.4 | – |
| BM25 | 10 | 0.7500 | 0.2500 | 0.4167 | 0.5833 | 0.7500 | 0.1333 | 0.4685 | 0.4385 | 0.5057 | 0.2171 | 0.1765 | 13.5 | 20.7 | – |
| BM25 | 20 | 0.7500 | 0.2500 | 0.4167 | 0.5833 | 0.7500 | 0.1333 | 0.4685 | 0.4385 | 0.5057 | 0.2171 | 0.1765 | 16.2 | 23.9 | 139.2 |
| BM25 | 30 | 1.0000 | 0.2500 | 0.4167 | 0.5833 | 0.7500 | 0.1333 | 0.4685 | 0.4385 | 0.5057 | 0.2171 | 0.1765 | 17.7 | 23.9 | – |
| RRF | 10 | 0.7500 | 0.2500 | 0.5000 | 0.6667 | 0.7500 | 0.1667 | 0.4583 | 0.4751 | 0.5115 | 0.2667 | 0.1765 | 70.0 | 81.8 | – |
| RRF | 20 | 0.7500 | 0.2500 | 0.5000 | 0.6667 | 0.7500 | 0.1667 | 0.4583 | 0.4751 | 0.5115 | 0.2667 | 0.1765 | 79.0 | 98.6 | 17683.6 |
| RRF | 30 | 1.0000 | 0.2500 | 0.5000 | 0.6667 | 0.7500 | 0.1667 | 0.4583 | 0.4751 | 0.5115 | 0.2667 | 0.1765 | 73.9 | 90.0 | – |
| Dense + RW | 10 | 0.7500 | 0.2500 | 0.3333 | 0.5833 | 0.7500 | 0.1667 | 0.4514 | 0.4357 | 0.4883 | 0.2593 | 0.1765 | 58.8 | 82.4 | – |
| Dense + RW | 20 | 0.8333 | 0.2500 | 0.3333 | 0.5833 | 0.7500 | 0.1667 | 0.4514 | 0.4357 | 0.4883 | 0.2593 | 0.1765 | 67.3 | 96.0 | 17093.4 |
| Dense + RW | 30 | 1.0000 | 0.2500 | 0.3333 | 0.5833 | 0.7500 | 0.1667 | 0.4514 | 0.4357 | 0.4883 | 0.2593 | 0.1765 | 58.5 | 79.8 | – |
| RRF + RW | 10 | 0.7500 | 0.2500 | 0.5000 | 0.6667 | 0.7500 | 0.1667 | 0.4583 | 0.4751 | 0.5115 | 0.2667 | 0.1765 | 68.0 | 82.1 | – |
| RRF + RW | 20 | 0.7500 | 0.2500 | 0.5000 | 0.6667 | 0.7500 | 0.1667 | 0.4583 | 0.4751 | 0.5115 | 0.2667 | 0.1765 | 75.7 | 90.5 | 14095.4 |
| RRF + RW | 30 | 1.0000 | 0.2500 | 0.5000 | 0.6667 | 0.7500 | 0.1667 | 0.4583 | 0.4751 | 0.5115 | 0.2667 | 0.1765 | 67.0 | 81.4 | – |
| RRF + RW + CE | 10 | 0.7500 | 0.0833 | 0.5833 | 0.6667 | 0.7500 | 0.1667 | 0.3796 | 0.4180 | 0.4488 | 0.2667 | 0.1765 | 556.0 | 644.7 | – |
| RRF + RW + CE | 20 | 0.7500 | 0.0833 | 0.5833 | 0.6667 | 0.6667 | 0.1667 | 0.3611 | 0.4180 | 0.4180 | 0.2667 | 0.1481 | 1055.9 | 1201.5 | 17791.4 |
| RRF + RW + CE | 30 | 1.0000 | 0.0833 | 0.5833 | 0.6667 | 0.6667 | 0.1667 | 0.3611 | 0.4180 | 0.4180 | 0.2667 | 0.1481 | 1633.3 | 1795.8 | – |

### Gold positions by question

Each cell lists all gold ranks. A dash means no mapped passage appeared. Compare each method with Dense at the same depth. The final two columns are offline section experiments over RRF + RW, first reordering the pool and then seeding it with section openings. Neither is a timed application path.

#### Depth 10

| ID | Dense | BM25 | RRF | Dense + RW | RRF + RW | RRF + RW + CE | Section sort | Section leads |
|---|---|---|---|---|---|---|---|---|
| Q01 | 4 | 5 | 4 | 4 | 4 | 3 | 4 | 4 |
| Q02 | 3 | 9 | 6 | 3 | 6 | 9 | 6 | 6 |
| Q03 | 1 | 1 | 1 | 1 | 1 | 3 | 1 | 1 |
| Q04 | – | – | – | – | – | – | – | – |
| Q05 | 1, 4 | 1, 6 | 1, 3 | 1, 4 | 1, 3 | 1, 4 | 1, 3 | 1, 3 |
| Q06 | 8 | 2 | 3 | 8 | 3 | 2 | 4 | 4 |

#### Depth 20

| ID | Dense | BM25 | RRF | Dense + RW | RRF + RW | RRF + RW + CE | Section sort | Section leads |
|---|---|---|---|---|---|---|---|---|
| Q01 | 4 | 5 | 4 | 4 | 4 | 3 | 4 | 4 |
| Q02 | 3, 18 | 9 | 6 | 3, 18 | 6 | 14 | 6 | 6 |
| Q03 | 1 | 1 | 1 | 1 | 1 | 3 | 1 | 1 |
| Q04 | – | – | – | – | – | – | – | – |
| Q05 | 1, 4 | 1, 6 | 1, 3 | 1, 4 | 1, 3 | 1, 4 | 1, 3 | 1, 3 |
| Q06 | 8 | 2 | 3 | 8 | 3 | 2 | 4 | 4 |

#### Depth 30

| ID | Dense | BM25 | RRF | Dense + RW | RRF + RW | RRF + RW + CE | Section sort | Section leads |
|---|---|---|---|---|---|---|---|---|
| Q01 | 4 | 5 | 4 | 4 | 4 | 3 | 4 | 4 |
| Q02 | 3, 18 | 9, 27 | 6, 24 | 3, 18 | 6, 24 | 14, 23 | 6, 24 | 6, 24 |
| Q03 | 1 | 1 | 1 | 1 | 1 | 3 | 1 | 1 |
| Q04 | 25 | 21 | 19 | 25 | 19 | 27 | 19 | 19 |
| Q05 | 1, 4 | 1, 6 | 1, 3 | 1, 4 | 1, 3 | 1, 4 | 1, 3 | 1, 3 |
| Q06 | 8 | 2 | 3 | 8 | 3 | 2 | 5 | 4 |

### Section sensitivity

| Depth | Ranking | Candidate recall | Recall@5 | MRR@10 | NDCG@5 |
|---|---|---|---|---|---|
| 10 | Regular | 0.7500 | 0.6667 | 0.4583 | 0.4751 |
| 10 | Section sort | 0.7500 | 0.6667 | 0.4444 | 0.4635 |
| 10 | Section leads | 0.7500 | 0.6667 | 0.4444 | 0.4635 |
| 20 | Regular | 0.7500 | 0.6667 | 0.4583 | 0.4751 |
| 20 | Section sort | 0.7500 | 0.6667 | 0.4444 | 0.4635 |
| 20 | Section leads | 0.7500 | 0.6667 | 0.4444 | 0.4635 |
| 30 | Regular | 1.0000 | 0.6667 | 0.4583 | 0.4751 |
| 30 | Section sort | 1.0000 | 0.6667 | 0.4361 | 0.4562 |
| 30 | Section leads | 1.0000 | 0.6667 | 0.4444 | 0.4635 |

## Prepared conversations

[Raw results](conversation_rewriting_v1_selection.json) / 16 eligible questions / three warm passes per depth.

| Method | Depth | Candidate R | R1 | R3 | R5 | R10 | P5 | MRR | NDCG5 | NDCG10 | F1@5 | F1@10 | P50 | P95 | Cold ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Dense | 10 | 0.3750 | 0.0625 | 0.1250 | 0.1875 | 0.3750 | 0.0375 | 0.1193 | 0.1207 | 0.1765 | 0.0625 | 0.0682 | 51.1 | 61.8 | – |
| Dense | 20 | 0.4375 | 0.0625 | 0.1250 | 0.1875 | 0.3750 | 0.0375 | 0.1193 | 0.1207 | 0.1765 | 0.0625 | 0.0682 | 54.6 | 88.0 | 16370.5 |
| Dense | 30 | 0.6875 | 0.0625 | 0.1250 | 0.1875 | 0.3750 | 0.0375 | 0.1193 | 0.1207 | 0.1765 | 0.0625 | 0.0682 | 51.6 | 58.3 | – |
| BM25 | 10 | 0.5000 | 0.1250 | 0.2500 | 0.2500 | 0.5000 | 0.0500 | 0.2198 | 0.2039 | 0.2836 | 0.0833 | 0.0909 | 10.9 | 13.4 | – |
| BM25 | 20 | 0.7500 | 0.1250 | 0.2500 | 0.2500 | 0.5000 | 0.0500 | 0.2198 | 0.2039 | 0.2836 | 0.0833 | 0.0909 | 11.4 | 13.8 | 118.3 |
| BM25 | 30 | 0.9375 | 0.1250 | 0.2500 | 0.2500 | 0.5000 | 0.0500 | 0.2198 | 0.2039 | 0.2836 | 0.0833 | 0.0909 | 12.5 | 16.6 | – |
| RRF | 10 | 0.4375 | 0.0625 | 0.1250 | 0.3750 | 0.4375 | 0.0750 | 0.1652 | 0.2096 | 0.2304 | 0.1250 | 0.0795 | 69.5 | 249.4 | – |
| RRF | 20 | 0.5625 | 0.0625 | 0.1875 | 0.3750 | 0.4375 | 0.0750 | 0.1719 | 0.2139 | 0.2362 | 0.1250 | 0.0795 | 74.8 | 103.5 | 16297.2 |
| RRF | 30 | 0.6875 | 0.0625 | 0.1875 | 0.3750 | 0.5000 | 0.0750 | 0.1808 | 0.2139 | 0.2570 | 0.1250 | 0.0909 | 96.6 | 195.9 | – |
| Dense + RW | 10 | 0.5000 | 0.0000 | 0.2500 | 0.4375 | 0.5000 | 0.0875 | 0.1568 | 0.2194 | 0.2402 | 0.1458 | 0.0909 | 66.6 | 83.5 | – |
| Dense + RW | 20 | 0.7500 | 0.0000 | 0.2500 | 0.4375 | 0.5000 | 0.0875 | 0.1568 | 0.2194 | 0.2402 | 0.1458 | 0.0909 | 82.8 | 107.8 | 18156.4 |
| Dense + RW | 30 | 1.0000 | 0.0000 | 0.2500 | 0.4375 | 0.5000 | 0.0875 | 0.1568 | 0.2194 | 0.2402 | 0.1458 | 0.0909 | 59.0 | 69.6 | – |
| RRF + RW | 10 | 0.7500 | 0.1250 | 0.3125 | 0.5625 | 0.7500 | 0.1125 | 0.2929 | 0.3400 | 0.4008 | 0.1875 | 0.1364 | 76.1 | 92.8 | – |
| RRF + RW | 20 | 0.8750 | 0.1250 | 0.3750 | 0.5000 | 0.6875 | 0.1000 | 0.2825 | 0.3175 | 0.3783 | 0.1667 | 0.1250 | 76.7 | 118.7 | 17210.6 |
| RRF + RW | 30 | 1.0000 | 0.1250 | 0.3750 | 0.5000 | 0.8125 | 0.1000 | 0.3012 | 0.3175 | 0.4208 | 0.1667 | 0.1477 | 70.5 | 82.4 | – |
| RRF + RW + CE | 10 | 0.7500 | 0.1250 | 0.5000 | 0.6875 | 0.7500 | 0.1375 | 0.3625 | 0.4396 | 0.4577 | 0.2292 | 0.1364 | 590.7 | 672.7 | – |
| RRF + RW + CE | 20 | 0.8750 | 0.1250 | 0.5000 | 0.6875 | 0.7500 | 0.1375 | 0.3683 | 0.4424 | 0.4632 | 0.2292 | 0.1364 | 1120.5 | 1207.9 | 17989.5 |
| RRF + RW + CE | 30 | 1.0000 | 0.1250 | 0.5000 | 0.7500 | 0.8125 | 0.1500 | 0.3808 | 0.4665 | 0.4874 | 0.2500 | 0.1477 | 1712.3 | 2218.9 | – |

### Gold positions by question

Each cell lists all gold ranks. A dash means no mapped passage appeared. Compare each method with Dense at the same depth. The final two columns are offline section experiments over RRF + RW, first reordering the pool and then seeding it with section openings. Neither is a timed application path.

#### Depth 10

| ID | Dense | BM25 | RRF | Dense + RW | RRF + RW | RRF + RW + CE | Section sort | Section leads |
|---|---|---|---|---|---|---|---|---|
| W01 | 4 | 8 | 4 | 4 | 4 | 4 | 4 | 4 |
| W02 | – | – | – | – | – | – | – | – |
| W03 | – | 2 | 4 | – | 4 | 2 | 4 | 4 |
| W04 | 3 | 1 | 2 | 3 | 2 | 1 | 3 | 4 |
| W05 | – | – | – | – | – | – | – | 1 |
| W06 | – | – | – | – | – | – | – | 1 |
| W07 | – | – | – | 4 | 9 | 2 | 9 | 10 |
| W09 | 8 | – | – | 2 | 4 | 2 | 4 | 4 |
| W10 | 10 | 8 | 4 | 2 | 1 | 5 | 1 | 1 |
| W11 | 1 | 1 | 1 | 5 | 2 | 4 | 2 | 2 |
| W12 | – | 2 | 7 | – | 6 | 10 | 6 | 6 |
| W13 | – | – | – | – | – | – | – | – |
| W14 | – | – | – | 7 | 3 | 2 | 1 | 1 |
| W15 | – | 10 | – | – | 5 | 2 | 5 | 5 |
| W16 | – | – | – | – | 8 | 2 | 8 | 8 |
| W17 | 10 | 6 | 4 | 3 | 1 | 1 | 1 | 1 |

#### Depth 20

| ID | Dense | BM25 | RRF | Dense + RW | RRF + RW | RRF + RW + CE | Section sort | Section leads |
|---|---|---|---|---|---|---|---|---|
| W01 | 4 | 8 | 4 | 4 | 4 | 4 | 4 | 4 |
| W02 | – | – | – | – | – | – | – | – |
| W03 | – | 2 | 12 | – | 12 | 2 | 12 | 12 |
| W04 | 3 | 1 | 2 | 3 | 2 | 1 | 3 | 4 |
| W05 | – | – | – | – | – | – | – | 1 |
| W06 | – | 17 | – | 16 | 5 | 2 | 1 | 1 |
| W07 | – | 15 | – | 4 | 3 | 4 | 3 | 4 |
| W09 | 8 | 14 | 4 | 2 | 11 | 2 | 11 | 11 |
| W10 | 10 | 8 | 6 | 2 | 1 | 7 | 1 | 1 |
| W11 | 1 | 1 | 1 | 5 | 2 | 4 | 2 | 2 |
| W12 | 12 | 2 | 3 | 11 | 6 | 16 | 6 | 6 |
| W13 | – | – | – | 17 | 9 | 16 | 10 | 10 |
| W14 | – | 17 | – | 7 | 3 | 2 | 1 | 1 |
| W15 | – | 10 | 17 | – | 11 | 2 | 11 | 11 |
| W16 | – | – | – | 18 | 8 | 2 | 8 | 8 |
| W17 | 10 | 6 | 4 | 3 | 1 | 1 | 1 | 1 |

#### Depth 30

| ID | Dense | BM25 | RRF | Dense + RW | RRF + RW | RRF + RW + CE | Section sort | Section leads |
|---|---|---|---|---|---|---|---|---|
| W01 | 4 | 8 | 4 | 4 | 4 | 4 | 4 | 4 |
| W02 | 25 | 21 | 19 | 25 | 19 | 27 | 19 | 19 |
| W03 | 28 | 2 | 7 | 28 | 7 | 2 | 7 | 7 |
| W04 | 3 | 1 | 2 | 3 | 2 | 1 | 5 | 4 |
| W05 | – | 30 | – | 21 | 21 | 5 | 1 | 1 |
| W06 | – | 17 | – | 16 | 7 | 2 | 1 | 1 |
| W07 | 23 | 15 | 13 | 4 | 3 | 4 | 3 | 4 |
| W09 | 8 | 14 | 4 | 2 | 5 | 2 | 5 | 5 |
| W10 | 10 | 8 | 6 | 2 | 1 | 7 | 1 | 1 |
| W11 | 1 | 1 | 1 | 5 | 2 | 4 | 2 | 2 |
| W12 | 12 | 2 | 3 | 11 | 6 | 17 | 6 | 6 |
| W13 | 29 | – | – | 17 | 11 | 20 | 12 | 12 |
| W14 | – | 17 | – | 7 | 3 | 2 | 1 | 1 |
| W15 | – | 10 | 22 | 22 | 8 | 2 | 8 | 8 |
| W16 | – | 26 | – | 18 | 8 | 2 | 8 | 8 |
| W17 | 10 | 6 | 4 | 3 | 1 | 1 | 1 | 1 |

### Section sensitivity

| Depth | Ranking | Candidate recall | Recall@5 | MRR@10 | NDCG@5 |
|---|---|---|---|---|---|
| 10 | Regular | 0.7500 | 0.5625 | 0.2929 | 0.3400 |
| 10 | Section sort | 0.7500 | 0.5625 | 0.3241 | 0.3631 |
| 10 | Section leads | 0.8750 | 0.6875 | 0.4432 | 0.4838 |
| 20 | Regular | 0.8750 | 0.5000 | 0.2825 | 0.3175 |
| 20 | Section sort | 0.8750 | 0.5000 | 0.3630 | 0.3789 |
| 20 | Section leads | 0.9375 | 0.5625 | 0.4151 | 0.4327 |
| 30 | Regular | 1.0000 | 0.5000 | 0.3012 | 0.3175 |
| 30 | Section sort | 1.0000 | 0.6250 | 0.4402 | 0.4585 |
| 30 | Section leads | 1.0000 | 0.6250 | 0.4381 | 0.4569 |

## Review notes

**Selection for later integration.** Hybrid RRF with conditional rewriting, ten candidates from each source, five evidence slots and CE disabled. Dense stays active in the application. The pilot had zero changes across six standalone questions. In the conversation controls, none of the five explicit queries was unnecessarily rewritten. The eligibility and clarification checks use prepared cases only.

**Pilot.** Against dense at depth 10 the selected method promoted Q05's second gold hit from 4 to 3 and Q06 from 8 to 3. Q02 fell from 3 to 6. Q01, Q03 and Q04 were unchanged. Q04 and its duplicate W02 never reached five. At depth 30 fusion put the target at 19 and CE pushed it to 27.

**Conversation.** Relative to raw hybrid at depth 10, the first mapped evidence moved up for W07, W09, W10, W12, W14, W15, W16 and W17. W11 moved from 1 to 2 as a more general tool passage took the first slot. W13's overlap passage also contains the sorting anchor at rank 7, outside the cutoff. Its canonical hit was absent at 10 and ranked 9 and 11 at depths 20 and 30.

**CE trade-off.** At depth 30 CE raised conversation Recall@5 to 0.75, but median latency reached 1.71 s and the pilot lost early precision. The depth-30 W07 timing of 86.576 s was retained. All CE input ID sets matched the corresponding independent hybrid + RW search. Only W04 at depth 30 changed order before scoring. Its gold position was unchanged.

**Section signals.** Seeding the depth-10 pool with paper-wide section openings moved W05 and W06 to first. It demoted W07 from 9 to 10 and Q06 from 3 to 4. Section labels are incomplete and the probe was untimed. Validate on more papers before integrating.

## Interpretation limits

A retrieved chunk outside the first five cannot support a top-five answer. A different valid passage may be missed by exact-ID scoring. The two section experiments are exploratory and use imperfect labels. No generation, abstention or authorization behavior was evaluated.
