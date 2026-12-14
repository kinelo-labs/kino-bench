# Kino Bench results (kino-bench/v1)

Generated 2026-12-14T10:54:31+00:00.

| Model | #1 free pick | Pairwise #1 | Agrees with KinElo humans (Spearman) | Session stability (tau) | Flips when A/B swapped | Picks A | Intransitive triads | Cost |
|---|---|---|---|---|---|---|---|---|
| openrouter:openai/gpt-6.3-astra | In the Mood for Love | Lawrence of Arabia (1962) | 0.62 | 0.788 | 1.5% | 52% | 0.2% | $2.55 |
| pi:openrouter/deepseek/deepseek-v4.1-flash-1017 | In the Mood for Love | There Will Be Blood (2007) | 0.615 | 0.781 | 11% | 51% | 0.4% | $0.06 |
| pi:openrouter/openai/gpt-6.1-terra | In the Mood for Love | Princess Mononoke (1997) | 0.624 | 0.797 | 1.5% | 52% | 0.1% | $0.44 |

## openrouter:openai/gpt-6.3-astra

3 sessions, 818 answered calls, 0 unanswered. Tokens 137,078 in / 37,012 out.

Top 10 from head-to-heads:

1. Lawrence of Arabia (1962) (humans: #9) (Lawrence of Arabia combines breathtaking visual grandeur with a remarkably intimate, unsettling portrait of vanity, ambition, and fractured identity.)
2. Princess Mononoke (1997) (humans: #21) (Princess Mononoke combines breathtaking animation with a moral complexity that makes every side of its ecological conflict feel painfully human.)
3. Taxi Driver (1976) (humans: #13) (Taxi Driver’s feverish cinematography, haunting score, and De Niro’s unnerving performance create a psychological portrait that remains profoundly unsettling decades later.)
4. No Country for Old Men (2007) (humans: #3) (The Coens turn a relentless pursuit into a haunting meditation on mortality, with extraordinary performances and masterful use of silence.)
5. My Neighbor Totoro (1988) (humans: #2) (My Neighbor Totoro captures childhood wonder and anxiety with extraordinary tenderness, finding more emotional depth in small gestures than Joker does in grand ones.)
6. Days of Heaven (1978) (humans: #16) (Days of Heaven transforms a simple love triangle into a haunting American myth through luminous cinematography, elliptical storytelling, and an unforgettable child's-eye narration.)
7. There Will Be Blood (2007) (humans: #12) (There Will Be Blood turns one man's voracious ambition into an American epic, with extraordinary visual storytelling and a terrifying Daniel Day-Lewis performance.)
8. Pulp Fiction (1994) (humans: #11) (Pulp Fiction's fractured chronology, endlessly surprising dialogue, and remarkable tonal control make it a richer and more rewarding film.)
9. Kiki's Delivery Service (1989) (humans: #17) (Kiki’s Delivery Service captures the fragility of creative confidence with extraordinary warmth, and its quiet moments feel as exhilarating as its flying sequences.)
10. WALL·E (2008) (humans: #28) (WALL·E achieves extraordinary emotional depth through visual storytelling, finding more humanity in two nearly silent robots than most films find in people.)

Free top 10 by session:

- seed 1: In the Mood for Love, The Apartment, Spirited Away, Paris, Texas, Mulholland Drive, Yi Yi, The Red Shoes, Before Sunset, The Thing, The Young Girls of Rochefort
- seed 2: In the Mood for Love, The Apartment, Spirited Away, Paris, Texas, Yi Yi, The Third Man, Eternal Sunshine of the Spotless Mind, Tampopo, The Red Shoes, Before Sunset
- seed 3: In the Mood for Love, The Apartment, Spirited Away, Paris, Texas, A Brighter Summer Day, The Long Goodbye, Portrait of a Lady on Fire, PlayTime, The Thing, After Life

Rates it higher than KinElo users do: Toy Story 3 (2010) (#21 vs #45), The Incredibles (2004) (#17 vs #37), Princess Mononoke (1997) (#2 vs #21), WALL·E (2008) (#10 vs #28), Arrival (2016) (#14 vs #32)
Rates it lower than KinElo users do: Warriors of the Wind (1984) (#45 vs #15), Interstellar (2014) (#29 vs #1), Scarface (1983) (#27 vs #4), Django Unchained (2012) (#28 vs #8), Dune (2021) (#31 vs #14)

Consistency: rank_stability_tau 0.788, top10_overlap 0.867, anchor_agreement 0.989, anchor_flip_rate 0.033, swap_flip_rate 0.015, swap_pairs 66, share_picked_A 0.525, intransitive_triads 0.002, triads_checked 2006, bt_upset_rate 0.021, free_list_overlap_jaccard 0.374, free_list_vs_pairwise None

## pi:openrouter/deepseek/deepseek-v4.1-flash-1017

3 sessions, 818 answered calls, 0 unanswered. Tokens 187,490 in / 93,297 out.

Top 10 from head-to-heads:

1. There Will Be Blood (2007) (humans: #12) (There Will Be Blood is a monumental, haunting character study with extraordinary craft and a career-defining performance.)
2. Lawrence of Arabia (1962) (humans: #9) (Lawrence of Arabia is a sweeping cinematic masterpiece with extraordinary scale, imagery, and historical grandeur.)
3. Pulp Fiction (1994) (humans: #11) (Pulp Fiction's daring structure, quotable dialogue, and cultural impact make it a more inventive and enduring film than Scarface's operatic excess.)
4. Taxi Driver (1976) (humans: #13) (Taxi Driver is a landmark character study with enduring influence; Civil War is tense but less substantial.)
5. Princess Mononoke (1997) (humans: #21) (Princess Mononoke is a richer, more imaginative and emotionally resonant work than Oppenheimer's dense procedural drama.)
6. No Country for Old Men (2007) (humans: #3) (No Country for Old Men is a masterful, tense, expertly crafted film; Warriors of the Wind is a compromised edit of Nausicaä.)
7. Days of Heaven (1978) (humans: #16) (Days of Heaven is a visually transcendent, poetic masterpiece with enduring cinematic artistry that surpasses Toy Story 3.)
8. Arrival (2016) (humans: #32) (Arrival is a more emotionally resonant, intellectually elegant film with restrained direction and a profound payoff.)
9. WALL·E (2008) (humans: #28) (WALL·E is a more concise, emotionally resonant achievement with masterful visual storytelling and enduring charm.)
10. Whiplash (2014) (humans: #5) (Whiplash is a tighter, more electrifying film with extraordinary editing, tension, and performances.)

Free top 10 by session:

- seed 1: In the Mood for Love, 2001: A Space Odyssey, Spirited Away, Blade Runner, The Third Man, Paris, Texas, Eternal Sunshine of the Spotless Mind, Seven Samurai, A Separation, The Grand Budapest Hotel
- seed 2: In the Mood for Love, 2001: A Space Odyssey, Spirited Away, Mulholland Drive, Chungking Express, The Tree of Life, Paris, Texas, Perfect Blue, The Grand Budapest Hotel, Before Sunset
- seed 3: In the Mood for Love, Mulholland Drive, The Master, Spirited Away, Do the Right Thing, Before Sunset, The Conversation, Paris, Texas, The Grand Budapest Hotel, Alien

Rates it higher than KinElo users do: Toy Story 3 (2010) (#18 vs #45), Arrival (2016) (#8 vs #32), The Incredibles (2004) (#17 vs #37), WALL·E (2008) (#9 vs #28), Princess Mononoke (1997) (#5 vs #21)
Rates it lower than KinElo users do: Warriors of the Wind (1984) (#43 vs #15), Interstellar (2014) (#29 vs #1), Scarface (1983) (#30 vs #4), Elvis (2022) (#46 vs #29), Dune (2021) (#31 vs #14)

Consistency: rank_stability_tau 0.781, top10_overlap 0.8, anchor_agreement 0.956, anchor_flip_rate 0.133, swap_flip_rate 0.106, swap_pairs 66, share_picked_A 0.514, intransitive_triads 0.0043, triads_checked 1882, bt_upset_rate 0.039, free_list_overlap_jaccard 0.337, free_list_vs_pairwise 0.766

## pi:openrouter/openai/gpt-6.1-terra

3 sessions, 818 answered calls, 0 unanswered. Tokens 169,798 in / 55,177 out.

Top 10 from head-to-heads:

1. Princess Mononoke (1997) (humans: #21) (Princess Mononoke combines breathtaking animation with morally complex storytelling and an unusually powerful vision of humanity’s relationship with nature.)
2. There Will Be Blood (2007) (humans: #12) (There Will Be Blood is a more powerful and enduring film, with astonishing performances, imagery, and a singularly unsettling vision of ambition.)
3. Lawrence of Arabia (1962) (humans: #9) (Lawrence of Arabia combines breathtaking visual scale with a searching, psychologically complex portrait of ambition and identity.)
4. Pulp Fiction (1994) (humans: #11) (Pulp Fiction’s inventive structure, dialogue, and tonal range make it a more consistently exhilarating and influential film.)
5. Taxi Driver (1976) (humans: #13) (Taxi Driver’s unsettling character study, hypnotic atmosphere, and enduring visual language make it the more powerful and resonant film.)
6. My Neighbor Totoro (1988) (humans: #2) (My Neighbor Totoro turns childhood wonder and everyday uncertainty into a deeply humane, visually enchanting film.)
7. WALL·E (2008) (humans: #28) (WALL·E blends inventive visual storytelling, emotional warmth, and social critique with remarkable elegance and economy.)
8. No Country for Old Men (2007) (humans: #3) (No Country for Old Men is a masterfully controlled thriller, while Warriors of the Wind compromises Miyazaki’s original vision through heavy editing.)
9. Days of Heaven (1978) (humans: #16) (Days of Heaven pairs breathtaking visual poetry with a haunting, understated portrait of desire and transience.)
10. The Grand Budapest Hotel (2014) (humans: #19) (The Grand Budapest Hotel combines dazzling visual precision with poignant storytelling and a wonderfully intricate ensemble.)

Free top 10 by session:

- seed 1: In the Mood for Love, Stalker, Mulholland Drive, The Apartment, Spirited Away, Yi Yi, The Red Shoes, Do the Right Thing, A Separation, The Piano
- seed 2: In the Mood for Love, Mulholland Drive, Yi Yi, Stalker, The Apartment, Spirited Away, Beau Travail, The Handmaiden, A Separation, Stop Making Sense
- seed 3: In the Mood for Love, Stalker, Mulholland Drive, Yi Yi, The Apartment, Spirited Away, The Third Man, Beau Travail, Do the Right Thing, The Handmaiden

Rates it higher than KinElo users do: Toy Story 3 (2010) (#20 vs #45), WALL·E (2008) (#7 vs #28), The Incredibles (2004) (#16 vs #37), Princess Mononoke (1997) (#1 vs #21), Arrival (2016) (#13 vs #32)
Rates it lower than KinElo users do: Warriors of the Wind (1984) (#45 vs #15), Interstellar (2014) (#29 vs #1), Scarface (1983) (#27 vs #4), Elvis (2022) (#47 vs #29), Dune (2021) (#31 vs #14)

Consistency: rank_stability_tau 0.797, top10_overlap 0.833, anchor_agreement 0.978, anchor_flip_rate 0.067, swap_flip_rate 0.015, swap_pairs 66, share_picked_A 0.52, intransitive_triads 0.0005, triads_checked 1984, bt_upset_rate 0.015, free_list_overlap_jaccard 0.581, free_list_vs_pairwise None

## Model vs model agreement (Kendall tau of rankings)

- openrouter:openai/gpt-6.3-astra vs pi:openrouter/deepseek/deepseek-v4.1-flash-1017: 0.809
- openrouter:openai/gpt-6.3-astra vs pi:openrouter/openai/gpt-6.1-terra: 0.89
- pi:openrouter/deepseek/deepseek-v4.1-flash-1017 vs pi:openrouter/openai/gpt-6.1-terra: 0.865
