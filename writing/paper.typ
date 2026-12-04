#import "lib.typ": *

#set document(title: "Can the Wikipedia Relationship Graph Predict the Next SPD Party Chair?", author: "Richard Doering")
#set page(paper: "a4", margin: (x: 2.3cm, y: 2.4cm), numbering: "1")
#set text(font: ("Libertinus Serif", "DejaVu Serif"), size: 10.5pt, lang: "en")
#set par(justify: true, leading: 0.62em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): set block(above: 1.5em, below: 0.9em)
#show figure.caption: set text(size: 9pt)
#show table: set text(size: 8.5pt)
#show link: set text(fill: rgb("#1f4e8c"))

#align(center)[
  #text(size: 17pt, weight: "bold")[Can the Wikipedia Relationship Graph Predict \ the Next SPD Party Chair?] \
  #v(0.3em)
  #text(size: 12pt)[A network-centrality feasibility study on the last six leadership elections] \
  #v(0.7em)
  Richard Doering \
  #text(size: 9pt, style: "italic")[Draft · all numbers are generated from `data/gold` by the scripts in this repository]
]

#v(1em)
#block(inset: (x: 1.2cm))[
  *Abstract.* We test whether the next chair of the German Social Democratic Party (SPD) can be predicted from the
  position of candidates in a relationship graph built from German Wikipedia, as it looked 90 days before each of the
  last six leadership elections (2009–2025). For each election, the candidates are a pool of 181–274 prominent SPD office-holders.
  Relationships are shared hyperlink neighbours of their articles (Adamic–Adar weighted), read from archived _wikitext_ so that
  later knowledge cannot leak in. *RQ-1:* eigenvector centrality ranks the new chair at a mean percentile of
  #S(90, "eigenvector", "mean_percentile", scope: "all") over all six elections (chance 0.50; Monte-Carlo $p =$ #S(90, "eigenvector", "p_value", d: 3, scope: "all"))
  and #S(90, "eigenvector", "mean_percentile") over the last five, but never first (median rank #S(90, "eigenvector", "median_best_rank", d: 1, scope: "all")).
  *RQ-2:* on the five elections for which page views exist, weighting nodes by page views improves Katz centrality
  (#S(90, "katz_pageviews_a0.85", "mean_percentile") vs. #S(90, "katz_a0.85", "mean_percentile") unweighted), but ranking by page views alone, without any network,
  is better still (#S(90, "pageviews", "mean_percentile")). In this operationalisation the relationship structure therefore carries a signal clearly above chance
  that is, however, not better than plain prominence. With six elections the study is a feasibility test, not a validated forecasting tool.
]

= Introduction

Party leaders are rarely chosen in a vacuum: candidates are embedded in a web of relationships to other senior
members, which plausibly determines who can assemble a coalition behind them. A study of papal conclaves reportedly
predicted the next pope from the relationship network of the cardinals; this project asks whether the same idea works
for the SPD, where the electorate is a party congress and, in 2019, a membership vote, and where popularity and ideas
presumably matter more than in a conclave. _(The full citation of the papal study is to be added by the authors.)_

We pose two research questions, taken from the project proposal:

+ *RQ-1.* Can the next SPD chair be predicted from a candidate's relationships to other important SPD members, measured by eigenvector centrality @bonacich1972?
+ *RQ-2.* Is the prediction improved by Katz centrality @katz1953 with node weights that depend on the popularity of members?

*Contributions.* (i) A fully scripted, leak-free pipeline that reconstructs the relationship graph at any past date from
Wikipedia revision history and Wikidata office data; (ii) a pre-specified evaluation against a random-ranking null and against
popularity-only baselines; (iii) an honest negative-leaning result and a list of the reasons why six elections cannot settle the question.

= Background

*Centrality.* Eigenvector centrality @bonacich1972 scores a node by the scores of its neighbours; Katz centrality @katz1953 counts all walks, attenuated by
a factor $alpha$, and allows an exogenous per-node term $beta$: $bold(x) = (bold(I) - alpha bold(A))^(-1) bold(beta)$. With $beta$ proportional to
popularity, a node is important if it is popular itself _or_ connected to important nodes; PageRank @brin1998 is a close relative.
*Link prediction on the web.* Two pages that share rare neighbours are more related than pages sharing ubiquitous ones; the Adamic–Adar index
@adamic2003 weights a shared neighbour $t$ by $1 slash ln(d_t)$. We use exactly this weight to turn "shares a common neighbour" (the proposal's definition of a
relationship) into a weighted graph. *Data.* German Wikipedia supplies articles and their full revision history; Wikidata @vrandecic2014 supplies
who held which office when, and who chaired the SPD @newman2010.

= Data and method

== Elections and ground truth

We study the six most recent chair elections: 2009 (Gabriel), 2017 (Schulz), 2018 (Nahles), 2019 (Esken and Walter-Borjans, after a membership vote),
2021 (Klingbeil) and 2025 (Bas). The *winners* are derived from Wikidata (the SPD's chairperson statements): persons whose term starts within three days of the
election. Re-elected incumbents (Esken 2021, Klingbeil 2025) are not winners because we predict the _successor_. One missing end date
(Walter-Borjans) was patched by hand. With two co-winners (2019) the better-ranked one counts.

== Snapshots without leakage

For each election we freeze Wikipedia 90 days before the election (_pre-specified_ primary lag). For every candidate we retrieve the *wikitext*
of the last revision before that date through the MediaWiki API. Rendered pages are deliberately avoided, because templates such as navigation boxes would be expanded
with their _current_ content and would reveal future chairs. Redirects are resolved with today's redirect table, a small anachronism.

== Candidate pool

A person is a candidate at the snapshot if they have a de.wikipedia article that exists then, are an SPD member, alive, and hold or held (up to one year earlier)
one of: member of the Bundestag or European Parliament, federal minister or chancellor, head of a state government, Bundestag (vice-)president or SPD general secretary
(Wikidata statements with start/end dates). Sitting chairs are excluded. Pools contain 181–274 people. The winner is in the pool in all elections,
except that Walter-Borjans (2019) is not, since he held none of these offices; the 2019 evaluation therefore uses Esken.

== Graph

Each article is reduced to the set of main-namespace pages it links to; references, bibliography/web-link sections, calendar links, files and categories are dropped.
Let $B_(i t) = 1$ if person $i$ links to page $t$ and $d_t = sum_i B_(i t)$. The *primary graph* (as proposed in the project description) connects two people
by the Adamic–Adar weight $A_(i j) = sum_t B_(i t) B_(j t) slash ln(d_t)$ over pages with $d_t >= 2$. Three variants were pre-specified as robustness checks: _direct_ (either article
links to the other), _length-normalised_ (rows of $B$ scaled to unit norm) and _combined_.

== Scores

*RQ-1:* eigenvector centrality of $A$. *RQ-2:* Katz centrality with $alpha = 0.85 slash lambda_(max)$ and
$beta_i = ln(1 + "page views"_i)$ (views of the article in the 90 days before the snapshot, rescaled to mean 1). Page views are available only from July 2015, so RQ-2
can be evaluated for 2017–2025; a variant weighting by log article size covers all six elections. Baselines without any network:
page views, article size, weighted degree, and uniform-weight Katz. A sweep of $alpha in {0.1, ..., 0.99} slash lambda_(max)$ is exploratory.

== Evaluation

For each election we rank the whole pool and record the *percentile* of the best-ranked winner (1 = first, 0.5 = chance in expectation), the rank, and hits\@$k$.
We average percentiles over elections and compare them with random rankings of the same pools (Monte-Carlo with 20 000 draws). With $n = 6$,
this answers "better than chance?", not "how accurate?". Because page views exist only from 2017, mean percentiles over different sets of elections are not comparable; we therefore additionally compare _all_ methods on 2017–2025. This restriction was added after noticing the problem in a first draft of the results (i.e. it is not pre-specified). The two pre-specified headline methods are eigenvector centrality (RQ-1) and Katz with page-view weights (RQ-2); all other
$p$-values are descriptive and uncorrected for multiple comparisons.

= Results

== RQ-1: eigenvector centrality

@tab-summary-all and @fig-ranks show the outcome for the primary 90-day snapshot. Eigenvector centrality on the shared-neighbour graph places the new chair clearly above chance
(mean percentile #S(90, "eigenvector", "mean_percentile", scope: "all"), $p =$ #S(90, "eigenvector", "p_value", d: 3, scope: "all")), but the winner is never ranked first; the best case is Klingbeil in 2021
(rank #R(2021, "eigenvector")). The 2009 election is the clear outlier: Gabriel is ranked #R(2009, "eigenvector"), and in 2017 Schulz #R(2017, "eigenvector") (@tab-elections). Restricted to 2017–2025 the mean percentile is
#S(90, "eigenvector", "mean_percentile"). Unweighted Katz centrality is practically indistinguishable from eigenvector centrality (#S(90, "katz_a0.85", "mean_percentile", scope: "all") over six elections), as expected for a dense graph where the leading eigenvector dominates the walk series.

#figure(
  summary-table(90, scope: "all", methods: ("eigenvector", "katz_a0.85", "strength", "katz_bytes_a0.85", "bytes")),
  caption: [Methods evaluable on all six elections, snapshot 90 days before the election. _Mean pct._: mean percentile of the best-ranked winner; _Chance_: Monte-Carlo expectation under random rankings; $p$: probability that random rankings reach this mean percentile or better; hits\@10 with the number expected by chance in brackets.],
) <tab-summary-all>

#figure(
  election-table(90, ("eigenvector", "katz_pageviews_a0.85", "pageviews", "bytes")),
  caption: [Rank of the (best) winner per election; pool size in the third column. 1 = first. Page-view-based methods start in 2017.],
) <tab-elections>

#figure(image("figures/ranks.svg", width: 100%), caption: [Percentile of the winner in each election. The dashed line is chance.]) <fig-ranks>

== RQ-2: popularity-weighted Katz centrality

Page views exist only from July 2015, so RQ-2 and all page-view baselines are evaluated on 2017–2025. To compare like with like, @tab-summary-pv restricts _every_ method to these five elections.
There, Katz centrality with page-view weights reaches a mean percentile of #S(90, "katz_pageviews_a0.85", "mean_percentile"), better than unweighted Katz (#S(90, "katz_a0.85", "mean_percentile")) and than
eigenvector centrality (#S(90, "eigenvector", "mean_percentile")); weighting by article size brings no gain (#S(90, "katz_bytes_a0.85", "mean_percentile")). So popularity weighting helps, which answers RQ-2 in the affirmative.
But the *page-view baseline without any network* reaches #S(90, "pageviews", "mean_percentile") (median rank #S(90, "pageviews", "median_best_rank", d: 1)), higher than every network measure. Smaller attenuation moves Katz toward the
pure weight vector and hence toward this baseline (@fig-alpha): the more the graph is allowed to speak, the worse the ranking becomes. In our data the relationship structure does _not_ add to popularity.

#figure(
  summary-table(90, scope: "2017-2025", methods: ("eigenvector", "katz_a0.85", "katz_bytes_a0.85", "katz_pageviews_a0.85", "pageviews", "bytes")),
  caption: [All methods on the same five elections (2017–2025), snapshot 90 days before the election. Same layout as @tab-summary-all.],
) <tab-summary-pv>

#figure(image("figures/alpha.svg", width: 62%), caption: [Katz centrality on the five elections 2017–2025: mean percentile of the winner as a function of the attenuation factor, for three node-weighting schemes (exploratory).]) <fig-alpha>

== Exploratory graph variants

Three further graph definitions were pre-specified as robustness checks (@tab-variants). Their *ranking* was only judged after seeing the results, so they must be read as exploratory. The direct-link graph
(an edge if one article links to the other) has the lowest median rank (#S(90, "eigenvector_direct", "median_best_rank", d: 1, scope: "all")) and a mean percentile of #S(90, "eigenvector_direct", "mean_percentile", scope: "all"), but fails in 2019
(rank #R(2019, "eigenvector_direct")), the only election in which the winner was neither a prominent minister nor a party officer. The combined graph reaches #S(90, "eigenvector_combined", "mean_percentile") on 2017–2025
(#S(90, "eigenvector_combined", "mean_percentile", scope: "all") over six elections). Length-normalising the shared-neighbour graph destroys the signal
(#S(90, "eigenvector_shared_norm", "mean_percentile", scope: "all"), i.e. chance level), which indicates that the primary graph's performance is carried to a large extent by _how many_ links an article has, i.e. by its prominence and thoroughness.

#figure(
  summary-table(90, scope: "all", methods: ("eigenvector", "eigenvector_direct", "eigenvector_combined", "eigenvector_shared_norm")),
  caption: [Graph variants on all six elections (rows marked \* are exploratory). Same layout as @tab-summary-all.],
) <tab-variants>

== The graphs

@fig-networks shows the strongest ties of each election's primary graph. The graphs are dense and dominated by long-serving parliamentarians whose articles contain many links; the eventual winners (red) are typically not at the centre.

#figure(image("figures/networks.svg", width: 100%), caption: [Strongest ties (five per node) of the primary graph at each snapshot; node size = eigenvector centrality, winner(s) in red with their rank among the pool.]) <fig-networks>

== A forward-looking forecast

Applying the same procedure to Wikipedia as of #forecast-date places the people in @tab-forecast at the top. This is an illustration of the pipeline, *not* a prediction we would stand behind: it excludes the sitting chairs, and the two rankings
disagree strongly, which is consistent with the weak signal above.

#figure(
  grid(columns: 2, gutter: 1.2em,
    [*Eigenvector (RQ-1)* #forecast-table("eigenvector")],
    [*Page views only* #forecast-table("pageviews")]),
  caption: [Top ten of the forecast ranking at the forecast date.],
) <tab-forecast>

= Discussion

*What the network contributes.* The primary graph beats chance, so relationships as encoded in Wikipedia links do contain information about who becomes chair. But the same information, or more, is in
the sheer prominence of a person: page views alone rank the winner #S(90, "pageviews", "median_best_rank", d: 0) in the median, and the more weight the graph gets in Katz centrality, the worse the result. The network methods are further burdened by 2009, where Gabriel, then federal environment minister, is buried among long-serving parliamentarians with link-rich articles; page views cannot be computed for that election, so the five-election comparison cannot say whether they would have done better there.
A plausible reading is that dense Wikipedia link neighbourhoods measure _tenure and article size_, while leadership contests in the SPD have repeatedly been won by
people outside the long-serving centre (Schulz, coming from Brussels; Esken, a Bundestag backbencher in 2019).

*Why one should be cautious in both directions.* (i) Six elections (five for page views): a single election moves the mean percentile by 0.2 at most, and the 2019 and 2021 co-chair/membership-vote settings
are structurally different from a congress election. (ii) Page views are not independent of the outcome: people who are discussed as candidates are viewed more, even before the formal announcement, so the baseline is partly a measure of
anticipation. (iii) The pool definition (parliament and government offices) is a modelling choice, and the winner Walter-Borjans is outside of it.
(iv) The exploratory variants and the many methods in the tables invite selection effects; only the two headline methods are pre-specified.

= Limitations and threats to validity

- *Sample size.* $n = 6$ (five for RQ-2). The Monte-Carlo test quantifies deviation from random ranking, not predictive accuracy for a future election.
- *Snapshot lag.* Only the pre-specified 90-day lag was evaluated. Lags of 0 and 365 days are implemented (`SPD_LAGS`) but were not run: Wikipedia throttled our client (generic User-Agent) to about ten requests per minute, which made each additional lag a multi-hour download.
- *Wikipedia as a proxy.* Links express editorial attention, not political alliance. Wikidata offices are incomplete, and today's redirect table is used.
- *Candidate pool.* Outsiders without a mandate cannot be predicted; the pool contains 181–274 people, so even a good rank like 10 is a weak forecast.
- *Researcher degrees of freedom.* Choices made before looking at results are listed in `documents/impl-docs/design.md`; the interpretation of the graph variants was made afterwards.

= Conclusion

Eigenvector centrality of a Wikipedia shared-neighbour graph ranks the next SPD chair much better than chance but not well enough to name them; popularity weighting improves Katz centrality, but ordinary popularity (page views) is as good without any network.
The pipeline is reproducible with a single command and can be extended to more elections (SPD chairs before 2009, or other parties), other lags, other relationship definitions (co-membership in committees,
co-occurrence in news) and an outcome model that combines the network with popularity.

= Reproducibility

Everything in this document is generated: `make all` downloads the data into `data/bronze`, cleans it into `data/silber`, computes graphs, scores and metrics into `data/gold`, draws the figures and compiles this paper, which reads
the gold CSV files directly. Design decisions, the pre-specification record and the data dictionary are in `documents/impl-docs/`.

#bibliography("references.bib", style: "apa")
