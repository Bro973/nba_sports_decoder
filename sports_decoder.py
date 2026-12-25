import statistics

def analyze_player(name, sport, stat_name, games, betting_line):
    """Compatibility with the original Sports Decoder v1 function."""
    values = [float(x) for x in games if x is not None]
    if not values:
        return {"player": name, "sport": sport, "stat": stat_name, "error": "No game data"}
    avg = statistics.mean(values)
    med = statistics.median(values)
    last5 = statistics.mean(values[:5])
    over = sum(x > betting_line for x in values) / len(values) * 100
    under = sum(x < betting_line for x in values) / len(values) * 100
    pushes = sum(x == betting_line for x in values) / len(values) * 100
    trend = "OVER" if last5 > avg else ("UNDER" if last5 < avg else "MIXED")
    return {
        "player": name, "sport": sport, "stat": stat_name,
        "average": avg, "median": med, "last5_average": last5,
        "over_rate": over, "under_rate": under, "push_rate": pushes,
        "trend": trend, "line": betting_line,
    }

def analyze_prop(values, betting_line):
    values = [float(x) for x in values if x is not None]
    if not values:
        raise ValueError("No game values supplied")
    last5 = values[:5]
    last10 = values[:10]
    over_count = sum(x > betting_line for x in values)
    under_count = sum(x < betting_line for x in values)
    push_count = sum(x == betting_line for x in values)
    n = len(values)
    return {
        "average": statistics.mean(values),
        "median": statistics.median(values),
        "last5_average": statistics.mean(last5),
        "last10_average": statistics.mean(last10),
        "over_rate": over_count / n * 100,
        "under_rate": under_count / n * 100,
        "push_rate": push_count / n * 100,
        "trend": "OVER" if statistics.mean(last5) > statistics.mean(values) else ("UNDER" if statistics.mean(last5) < statistics.mean(values) else "MIXED"),
        "games": n,
    }

def american_to_decimal(odds):
    odds = float(odds)
    return 1 + (odds / 100 if odds > 0 else 100 / abs(odds))

def parlay_probability(probabilities):
    result = 1.0
    for p in probabilities:
        result *= float(p)
    return result
