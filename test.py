def persistence(n):
    # your code
    res=len(str(n))
    rest = 1
    it = 0
    while res > 1:
        while len(str(n)) > 1:
            for i in range(len(str(n))):
                rest *= int(str(n)[i])
            n = rest
            print(f"I: {it}, N: {n}, Rest: {rest}")
            res=len(str(n))
            rest = 1
            it += 1
        reduce(4)
    return it


print(persistence(39))  # Output: 3