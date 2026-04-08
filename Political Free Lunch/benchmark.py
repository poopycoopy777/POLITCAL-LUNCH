import timeit
import re

def _extract_sender_name_original(body):
    if not body:
        return None
    import re
    # "unsubscribed from texts from NAME and will"
    m = re.search(r'unsubscribed from texts from (.+?)(?:\s+and will|\s+BID|\.|\s*$)', body, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # "unsubscribed from NAME BID"
    m = re.search(r'unsubscribed from (.+?)(?:\s+BID|\s+and will|\.|\s*$)', body, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # "paid for by NAME"
    m = re.search(r'paid for by (.+?)(?:\.|,|\s*$)', body, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return None

EXTRACT_TEXTS_FROM = re.compile(r'unsubscribed from texts from (.+?)(?:\s+and will|\s+BID|\.|\s*$)', re.IGNORECASE)
EXTRACT_UNSUBSCRIBED_FROM = re.compile(r'unsubscribed from (.+?)(?:\s+BID|\s+and will|\.|\s*$)', re.IGNORECASE)
EXTRACT_PAID_FOR_BY = re.compile(r'paid for by (.+?)(?:\.|,|\s*$)', re.IGNORECASE)

def _extract_sender_name_optimized(body):
    if not body:
        return None
    m = EXTRACT_TEXTS_FROM.search(body)
    if m:
        return m.group(1).strip()
    m = EXTRACT_UNSUBSCRIBED_FROM.search(body)
    if m:
        return m.group(1).strip()
    m = EXTRACT_PAID_FOR_BY.search(body)
    if m:
        return m.group(1).strip()
    return None


if __name__ == '__main__':
    bodies = [
        "You have unsubscribed from texts from the Democratic Party and will no longer receive messages.",
        "Reply STOP to unsubscribe. Unsubscribed from Joe Biden BID",
        "Paid for by the Republican Party.",
        "Just a normal text message.",
        None,
        "You have unsubscribed from texts from Something Long that ends."
    ]

    def test_original():
        for body in bodies:
            _extract_sender_name_original(body)

    def test_optimized():
        for body in bodies:
            _extract_sender_name_optimized(body)

    num_iterations = 100000
    orig_time = timeit.timeit(test_original, number=num_iterations)
    opt_time = timeit.timeit(test_optimized, number=num_iterations)

    print(f"Original: {orig_time:.4f} seconds")
    print(f"Optimized: {opt_time:.4f} seconds")
    print(f"Improvement: {(orig_time - opt_time) / orig_time * 100:.2f}%")
