// Helpers: every number/table in the paper is read from data/gold (reproducible).
#let gold(name) = csv("/data/gold/" + name, row-type: dictionary)
#let num(s, d: 2) = if s == "" { "–" } else { str(calc.round(float(s), digits: d)) }
#let pct(s, d: 2) = num(s, d: d)

#let method-names = (
  "eigenvector": "Eigenvector (RQ-1)",
  "katz_pageviews_a0.85": "Katz + page views (RQ-2)",
  "katz_bytes_a0.85": "Katz, article-size weights (RQ-2)",
  "katz_a0.85": "Katz, uniform weights",
  "strength": "Weighted degree",
  "pageviews": "Page views only",
  "bytes": "Article size only",
  "eigenvector_direct": "Eigenvector, direct-link graph*",
  "eigenvector_shared_norm": "Eigenvector, length-normalised*",
  "eigenvector_combined": "Eigenvector, combined graph*",
)

#let summary-table(lag, methods: method-names.keys(), scope: "2017-2025") = {
  let rows = gold("metrics_summary.csv").filter(r => r.scope == scope and r.lag_days == str(lag) and r.method in methods)
  rows = methods.map(m => rows.filter(r => r.method == m)).flatten()
  table(
    columns: (auto, auto, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right, right),
    stroke: (x, y) => if y == 0 { (bottom: 0.6pt) } else { none },
    table.header([Method], [$n$], [Mean pct.], [Chance], [$p$], [Median rank], [Hits \@10 (chance)]),
    ..rows.map(r => (
      method-names.at(r.method, default: r.method), r.n_elections, num(r.mean_percentile), num(r.null_mean_percentile),
      (if float(r.p_value) < 0.001 { "<0.001" } else { num(r.p_value, d: 3) }), num(r.median_best_rank, d: 1), [#r.at("hits@10") (#num(r.at("null_hits@10"), d: 1))],
    )).flatten(),
  )
}

#let election-table(lag, methods) = {
  let rows = gold("metrics_per_election.csv").filter(r => r.lag_days == str(lag) and r.method in methods)
  let elections = rows.map(r => r.election).dedup()
  table(
    columns: (auto, auto, auto) + methods.map(_ => auto),
    align: (left, left, right) + methods.map(_ => right),
    inset: 4pt,
    stroke: (x, y) => if y == 0 { (bottom: 0.6pt) } else { none },
    table.header([Election], [New chair(s)], [Pool], ..methods.map(m => [#method-names.at(m, default: m)])),
    ..elections.map(e => {
      let rs = rows.filter(r => r.election == e)
      let first = rs.first()
      (e.slice(0, 4), first.winners, first.n_pool) + methods.map(m => {
        let r = rs.find(x => x.method == m)
        if r == none or r.best_rank == "" { "–" } else { num(r.best_rank, d: 0) }
      })
    }).flatten(),
  )
}

// Single values from the summary table, e.g. #S(90, "eigenvector", "mean_percentile")
#let S(lag, m, f, d: 2, scope: "2017-2025") = {
  let r = gold("metrics_summary.csv").find(r => r.scope == scope and r.lag_days == str(lag) and r.method == m)
  if f == "p_value" and float(r.at(f)) < 0.001 { "< 0.001" } else { num(r.at(f), d: d) }
}
// Best rank of the winner in one election
#let R(year, m, lag: 90) = {
  let r = gold("metrics_per_election.csv").find(r => r.lag_days == str(lag) and r.method == m and r.election.starts-with(str(year)))
  num(r.best_rank, d: 0)
}
#let forecast-table(m, n: 10) = {
  let rows = gold("forecast_top.csv").filter(r => r.method == m).slice(0, n)
  table(
    columns: (auto, 1fr), align: (right, left), stroke: (x, y) => if y == 0 { (bottom: 0.6pt) } else { none },
    table.header([Rank], [Person]), ..rows.map(r => (num(r.rank, d: 0), r.title)).flatten(),
  )
}

#let run-info = json("/data/gold/run_info.json")
#let forecast-date = datetime(year: int(run-info.forecast_date.slice(0, 4)), month: int(run-info.forecast_date.slice(5, 7)), day: int(run-info.forecast_date.slice(8, 10))).display("[day padding:none] [month repr:long] [year]")
