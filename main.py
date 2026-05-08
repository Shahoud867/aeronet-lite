from src.delivery_simulator import run_simulation


def print_summary(summary):
    print("\n--- [Step 20] Final Summary ---")
    print(
        f"Completed: {summary['completed']} | Delayed: {summary['delayed']} | "
        f"Failed: {summary['failed']} | Total: {summary['total']}"
    )


if __name__ == "__main__":
    result = run_simulation()
    print_summary(result["summary"])
