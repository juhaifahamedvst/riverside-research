# Model card: Riverside Research

| | |
| --- | --- |
| **For** | readers with a card who look for research papers, in English or Arabic |
| **Not for** | advice about health, law or money, decisions about people, school exams |
| **Responsible** | Grace Okafor, 555-0120. Technical questions: Leo Fernandes |
| **Models** | writes: Qwen3 4B instruct, on our own server. Searches: multilingual-e5-small |
| **Trained by us?** | no, neither of them. We only chose them and test them |
| **Data** | 40,000 titles and summaries from DOAJ (CC0). PDFs in reading rooms: only for that room |
| **How good** | see the README, after the exam |
| **Worse for** | not measured yet |
| **What it keeps** | the question without private things, and a pseudonym. Deleted after 30 days |
| **A person decides** | always. It only shows papers and quotes, and it can't do anything |
| **Switch it off** | `docker compose -f compose.prod.yaml stop people`. The search in the old catalogue still works |
| **Looked at again** | with each new model, and at the latest in July 2028 |
