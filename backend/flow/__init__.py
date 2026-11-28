"""flow: the rebuilt backend. Layers, strictly outward-in:

    math.py / derive.py   pure, no I/O
    repository.py         all SQL, thin
    pipeline.py           orchestration
    api.py                transport only
    main.py               assembly
"""
