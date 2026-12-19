jq -r 'select(.prob != null and .prob < 0.3) | .top1' logs/*.jsonl | sort | uniq -c | sort -rn | head -n 3
