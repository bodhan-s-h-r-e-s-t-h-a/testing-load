"""Interactive mode functions"""
def ask_continue(thread_id: int, total_threads: int) -> bool:
    """Ask user if they want to continue to next thread"""
    if thread_id >= total_threads - 1:
        return False  # Last thread, no need to ask
    
    while True:
        response = input(f"Continue to thread {thread_id + 1}? (y/n): ").strip().lower()
        if response in ['y', 'yes']:
            return True
        elif response in ['n', 'no']:
            return False
        else:
            print("Please enter 'y' or 'n'")

