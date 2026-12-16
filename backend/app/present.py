def inr(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    value = abs(int(paise))
    rupees, frac = divmod(value, 100)
    text = str(rupees)
    if len(text) <= 3:
        grouped = text
    else:
        head, tail = text[:-3], text[-3:]
        parts: list[str] = []
        while len(head) > 2:
            parts.append(head[-2:])
            head = head[:-2]
        if head:
            parts.append(head)
        grouped = ",".join(reversed(parts)) + "," + tail
    return f"{sign}₹{grouped}.{frac:02d}"
