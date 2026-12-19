
from app.services.rag import answer_from_documents

questions = [
    "What are the four core functions of the NIST AI Risk Management Framework?",
    "What does the framework say about managing AI risks?",
    "What is the capital of France?"
]

for question in questions:
    print("\n" + "=" * 70)
    print(f"QUESTION: {question}")
    print("=" * 70)

    answer = answer_from_documents(question)

    print("\nANSWER:")
    print(answer)
    print()
