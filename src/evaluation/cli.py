from __future__ import annotations

import argparse
import sys

from evaluation.generation_eval import evaluate_generation
from evaluation.retrieval_eval import evaluate_retrieval


def main() -> None:
    parser = argparse.ArgumentParser(description="Pareto4Proc2 Evaluation CLI")
    subparsers = parser.add_subparsers(dest="mode", required=True)

    retrieval_parser = subparsers.add_parser("retrieval", help="Evaluate retrieval pipeline")
    retrieval_parser.add_argument("--query", required=True)
    retrieval_parser.add_argument("--top-k", type=int, default=5)

    generation_parser = subparsers.add_parser("generation", help="Evaluate generation pipeline")
    generation_parser.add_argument("--query", required=True)
    generation_parser.add_argument("--top-k", type=int, default=5)

    args = parser.parse_args()

    if args.mode == "retrieval":
        evaluate_retrieval(query=args.query, top_k=args.top_k)
    elif args.mode == "generation":
        evaluate_generation(query=args.query, top_k=args.top_k)
    else:
        print(f"Unknown mode: {args.mode}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
