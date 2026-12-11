# Demo guide (3 minutes)

**Before you start:** run `uv run python -m scripts.bootstrap_demo` once, then start both servers. Open http://127.0.0.1:5173 in a wide browser window. The site works without internet because the fonts are self-hosted.

| Time | Do | Say |
|---|---|---|
| 0:00–0:25 | Home page. Change the bill from 1500 to 2200 and watch the right panel update. | "Three answers from the electricity bill. The answer updates as you type: size, new bill, what you pay after both subsidies, payback." |
| 0:25–0:50 | Click **See your full plan**. Point at the recommendation sentence. | "We test every size and pick the one with the best 25-year value that stays under OERC's 90% generation cap. It tells you which rule decided it." |
| 0:50–1:20 | Hover over May, then March, on the solar-year wheel. | "This is the April-to-March settlement year. The inner ring is credit banked with the DISCOM. On 31 March it resets, which is why oversizing wastes money." |
| 1:20–1:45 | Scroll to **Compare sizes** and click a bigger size. | "Bigger costs more but saves almost nothing extra: here are the units that would lapse." |
| 1:45–2:05 | **Where the money comes from**. | "₹78,000 central plus ₹60,000 from Odisha. Most calculators miss the state top-up." |
| 2:05–2:25 | **Ready to apply?**, then the Subsidy page. | "Seven steps to the national portal, the documents to keep ready, and the 31 March 2027 deadline." |
| 2:25–2:50 | **For DISCOMs** page. | "For the utility: where solar is, how much flows back each month, and the midday peak offset. Shown here on synthetic data, clearly labelled. It switches to Dataset S5 automatically." |
| 2:50–3:00 | **How we calculate**, model table. | "Every number traces to a rule or a stated assumption. Models are chosen by WAPE on consumers they never saw, and a simple average wins when it should." |

**If something breaks live:** stop the backend. Every page falls back to a stored sample with a yellow banner, so the demo continues.

**Do not** show Dataset S5 rows, screenshots of it, or extracts in the video or the deck.
