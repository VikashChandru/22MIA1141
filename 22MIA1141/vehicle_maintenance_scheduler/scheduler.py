from typing import List, Dict, Any, Tuple


def schedule_vehicles(
    vehicles: List[Dict[str, Any]],
    mechanic_hours: int
) -> Dict[str, Any]:
    n = len(vehicles)

    dp = [0] * (mechanic_hours + 1)
    selected = [[False] * (mechanic_hours + 1) for _ in range(n)]

    for i in range(n):
        duration = int(vehicles[i]["Duration"])
        impact = int(vehicles[i]["Impact"])

        for capacity in range(mechanic_hours, duration - 1, -1):
            take = impact + dp[capacity - duration]

            if take > dp[capacity]:
                dp[capacity] = take
                selected[i][capacity] = True

    chosen_tasks = []
    total_duration = 0
    capacity = mechanic_hours

    for i in range(n - 1, -1, -1):
        if selected[i][capacity]:
            task = vehicles[i]
            chosen_tasks.append(task)
            total_duration += int(task["Duration"])
            capacity -= int(task["Duration"])

    chosen_tasks.reverse()

    return {
        "mechanicHours": mechanic_hours,
        "totalImpact": dp[mechanic_hours],
        "totalDuration": total_duration,
        "remainingHours": mechanic_hours - total_duration,
        "selectedTaskCount": len(chosen_tasks),
        "selectedTasks": chosen_tasks
    }