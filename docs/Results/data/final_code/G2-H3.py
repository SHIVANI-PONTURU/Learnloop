class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next


def mergeTwo(l1, l2):
    dummy = ListNode()
    current = dummy

    while l1 and l2:
        if l1.val <= l2.val:
            current.next = l1
            l1 = l1.next
        else:
            current.next = l2
            l2 = l2.next

        current = current.next

    current.next = l1 or l2

    return dummy.next

def mergeKLists(lists):

    if not lists:
        return None

    result = lists[0]

    for i in range(1, len(lists)):
        result = mergeTwo(result, lists[i])

    return result

def build_linked(arr):
    dummy = ListNode()
    current = dummy

    for num in arr:
        current.next = ListNode(num)
        current = current.next

    return dummy.next


def to_list(node):
    result = []

    while node:
        result.append(node.val)
        node = node.next

    return result


# Test 1
lists1 = [
    build_linked([1,4,5]),
    build_linked([1,3,4]),
    build_linked([2,6])
]

print(to_list(mergeKLists(lists1)))
# expected [1,1,2,3,4,4,5,6]


# Test 2
lists2 = []

print(to_list(mergeKLists(lists2)))
# expected []


# Test 3
lists3 = [
    build_linked([])
]

print(to_list(mergeKLists(lists3)))
# expected []

lists4 = [
    build_linked([1,1,1]),
    build_linked([1,1]),
    build_linked([1])
]

print(to_list(mergeKLists(lists4)))
# expected [1,1,1,1,1,1]

lists5 = [
    build_linked([1,2,3,4,5,6,7,8,9,10]),
    build_linked([0]),
    build_linked([11])
]

print(to_list(mergeKLists(lists5)))
# expected [0,1,2,3,4,5,6,7,8,9,10,11]