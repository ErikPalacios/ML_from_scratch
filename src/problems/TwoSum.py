"""
Dado un arreglo (o lista) de números enteros 
llamado nums y un número entero llamado target (objetivo), 
tu tarea es encontrar dos números dentro del 
arreglo que sumen exactamente el valor del target, 
y devolver los índices (las posiciones) de esos dos números.
"""
import numpy as np

"""
Cases:
target=-1, num=2 c=-3
target=-1, num=-2 c=1
target =3, num=0 c=3
target =0, num=3 c=-3
target=-3, num=-3, c=0  
"""

def TwoSum(nums: list[int], target: int) -> list[int]:
    print(nums, target)
    flag = False
    indexes = []
    for i, num in enumerate(nums):
        if target-num in nums[i+1:] and not flag:
            flag = True
            newTarget = target-num
            indexes.append(i)
        else:
            if flag:
                if newTarget == num:
                    indexes.append(i)
                    break
    return indexes
# (nums, target, esperado)
casos = [
    ([2, 7, 11, 15],      9,  [0, 1]),   # el clásico
    ([3, 2, 4],           6,  [1, 2]),   # la pareja no toca la posición 0
    ([3, 3],              6,  [0, 1]),   # duplicados
    ([1, 5, 3, 7],       10,  [2, 3]),   # 3+7, no 5+7
    ([0, 4, 3, 0],        0,  [0, 3]),   # ceros, y el par está en los extremos
    ([-1,-2,-3,-4,-5],   -8,  [2, 4]),   # negativos
    ([3, 2, 4, 2],        5,  [0, 1]),   # el complemento aparece DOS veces
    ([1, 2, 3, 2, 2],     3,  [0, 1]),   # el complemento aparece TRES veces
]

for nums, target, esperado in casos:
    obtenido = TwoSum(list(nums), target)
    estado = "OK" if obtenido == esperado else "<-- MAL"
    print(f"{str(nums):20} target={target:>3}  ->  {str(obtenido):12} esperado {esperado}  {estado}")


