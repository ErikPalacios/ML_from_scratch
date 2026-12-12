def contains_duplicate(nums: list[int]) -> bool:
    return True if len(set(nums))<len(nums) else False


casos = [
    ([1, 2, 3, 1],              True),    # el 1 se repite
    ([1, 2, 3, 4],              False),   # todos distintos
    ([1, 1, 1, 3, 3, 4, 3, 2, 4, 2], True),
    ([],                        False),   # lista vacía
    ([7],                       False),   # un solo elemento
    ([-1, 0, 1, -1],            True),    # negativos
]

for caso, label in casos:
    result = contains_duplicate(caso)
    answer = " <--- CORRECT" if result == label else " <--- X"
    print(f"{result} {answer}")