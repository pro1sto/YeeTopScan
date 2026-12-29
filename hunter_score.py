def calculate_score(pnl_30d: float, pnl_90d: float, trades: int,
                    win_rate: float, drawdown=None):
    """Conservative heuristic score; not a prediction or verified leaderboard rank."""
    score = 0.0
    # Positive 30d and 90d realized results matter, but are capped.
    if pnl_30d > 0:
        score += min(25.0, 8.0 + (pnl_30d / 10000.0) ** 0.5 * 4.0)
    if pnl_90d > 0:
        score += min(20.0, 5.0 + (pnl_90d / 20000.0) ** 0.5 * 4.0)
    score += min(20.0, trades / 3.0)
    if trades:
        score += min(20.0, max(0.0, (win_rate - 40.0) * 0.8))
    # Missing drawdown data is penalized: it must not be treated as zero risk.
    if drawdown is None:
        score += 0.0
    elif drawdown <= 10:
        score += 15.0
    elif drawdown <= 20:
        score += 10.0
    elif drawdown <= 35:
        score += 4.0
    risk = "Неизвестен — нет полной equity-кривой" if drawdown is None else (
        "Низкий" if drawdown <= 10 else "Умеренный" if drawdown <= 20 else "Высокий"
    )
    # Penalize sparse or negative recent history.
    if trades < 10:
        score *= 0.65
    if pnl_30d <= 0:
        score *= 0.6
    return max(0.0, min(100.0, score)), risk
