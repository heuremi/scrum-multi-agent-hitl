def pending_interrupt(snapshot):
    """The question waiting in the deepest subgraph, or None."""
    for task in snapshot.tasks:
        if task.state is not None:
            return pending_interrupt(task.state)
    interrupts = [item for task in snapshot.tasks for item in task.interrupts]
    return interrupts[0] if interrupts else None
