"""A small open set of core mental models, written by The Business Engineer for this server.

The full Business Engineer library (811 mental models, with worked cases) is for members:
https://businessengineer.ai/subscribe. This open set is the core a model needs to reason about business and AI.
"""
from __future__ import annotations

MEMBERS_LIBRARY_NOTE = ("This is the open core set. The full library of 811 mental models with worked cases is part "
                        "of The Business Engineer membership: https://businessengineer.ai/subscribe")

MODELS = [
    {"key": "flywheel", "name": "Flywheel",
     "idea": "A loop where each turn makes the next one cheaper or stronger: more users bring more supply, which "
             "lowers cost, which brings more users. The loop is the strategy; products are where it shows.",
     "use_when": "A business claims compounding growth, or you need to explain why a leader keeps pulling away.",
     "test": "Name each step of the loop and the number that links one step to the next. A missing link means no flywheel.",
     "misuse": "Drawing a circle of nice outcomes with no mechanism between them.",
     "signals": ["flywheel", "compound", "loop", "momentum", "virtuous", "growth engine"]},
    {"key": "network_effects", "name": "Network effects",
     "idea": "The product is worth more to each user as more users join, directly (messaging) or across two sides "
             "(buyers and sellers).",
     "use_when": "Judging marketplaces, platforms, social products, developer ecosystems.",
     "test": "Does the hundredth user in a given market get more value than the tenth? Is the effect local or global?",
     "misuse": "Calling any large user base a network effect; most products only have scale.",
     "signals": ["network", "marketplace", "platform", "two-sided", "users", "ecosystem", "developers", "community"]},
    {"key": "bottleneck", "name": "Bottleneck shift",
     "idea": "The scarcest input in a value chain captures the most margin. When it is relieved, the constraint and "
             "the margin move to the next scarce input.",
     "use_when": "Asking who profits in AI infrastructure, supply chains, or any market growing faster than its inputs.",
     "test": "What is the binding constraint today, what relieves it, and what becomes scarce after?",
     "misuse": "Assuming today's bottleneck holder keeps the margin forever.",
     "signals": ["bottleneck", "constraint", "shortage", "supply", "capacity", "gpu", "power", "memory", "packaging",
                 "scarce", "lead time"]},
    {"key": "jevons", "name": "Jevons paradox",
     "idea": "When a resource gets cheaper to use, total use often rises more than the savings, so total spend grows.",
     "use_when": "Prices per unit of AI (tokens, compute) fall and someone predicts falling total spend.",
     "test": "Is demand price-elastic? Are there uses that only become viable at the new price?",
     "misuse": "Applying it where demand is capped (you only need so many tax returns).",
     "signals": ["cheaper", "price drop", "cost decline", "efficiency", "tokens", "demand", "deflation", "jevons"]},
    {"key": "commoditize_complement", "name": "Commoditize your complement",
     "idea": "A company makes the products next to its own cheap or free, so demand for its own product rises and "
             "the margin in the stack moves to it.",
     "use_when": "A company gives something away (open-weight models, free tools) and you ask why.",
     "test": "What does the free thing make more valuable, and who sells that?",
     "misuse": "Explaining every free product this way; some are just customer acquisition.",
     "signals": ["open source", "open-weight", "free", "give away", "complement", "open model", "subsidise"]},
    {"key": "own_vs_rent", "name": "Own vs rent",
     "idea": "Every capability is owned or rented. Rented inputs are available to rivals on the same terms; only what "
             "is owned, or a clean interface that lets you swap what is rented, protects the business.",
     "use_when": "Build vs buy, model vendor choice, platform dependency, moat claims.",
     "test": "If the supplier doubled the price or cut you off, how long until you replace them?",
     "misuse": "Owning everything; owning things that do not differentiate is just cost.",
     "signals": ["build", "buy", "vendor", "rent", "dependency", "api", "lock-in", "in-house", "outsource", "wrapper"]},
    {"key": "value_creation_vs_capture", "name": "Value creation vs value capture",
     "idea": "Creating value for customers and capturing part of it as profit are different problems. Many "
             "technologies create huge value that is captured by someone else, or by customers as lower prices.",
     "use_when": "A technology is clearly useful and you ask who will make money from it.",
     "test": "Who can raise prices without losing the customer? That party captures the value.",
     "misuse": "Equating usage or impact with profit.",
     "signals": ["value", "capture", "profit", "who makes money", "monetize", "margin", "pricing power"]},
    {"key": "switching_costs", "name": "Switching costs and residence",
     "idea": "Customers stay when leaving costs more than staying: data to move, workflows to rebuild, people to "
             "retrain. The business where the customer's work lives has the strongest version.",
     "use_when": "Judging retention, enterprise software, systems of record, AI agents that hold context.",
     "test": "List what a customer must move or redo to leave, and how long it takes.",
     "misuse": "Confusing annoyance with real cost; easy export can raise trust and retention.",
     "signals": ["switching", "retention", "churn", "lock-in", "system of record", "migration", "sticky", "context"]},
    {"key": "economies_of_scale", "name": "Economies of scale",
     "idea": "Fixed costs spread over more units make each unit cheaper; a leader can price below what smaller "
             "rivals can afford.",
     "use_when": "Capital-heavy markets: chips, cloud, data centres, logistics, model training.",
     "test": "How much of the cost is fixed, and does the leader pass the savings on to customers?",
     "misuse": "Ignoring diseconomies: coordination costs and the point where more scale stops helping.",
     "signals": ["scale", "fixed cost", "volume", "capex", "capital intensive", "cost advantage", "hyperscaler"]},
    {"key": "power_law", "name": "Power law (fat tails)",
     "idea": "In many business domains a few cases carry most of the value: a few customers, products, deals or "
             "hits. Averages mislead there.",
     "use_when": "Venture returns, customer revenue, content, claims, any distribution with outliers.",
     "test": "What share of the total do the top 5% of cases carry? Report the body and the tail separately.",
     "misuse": "Treating a thin-tailed domain as fat-tailed and chasing outliers that do not exist.",
     "signals": ["outlier", "tail", "concentration", "top customers", "hits", "venture", "power law", "few"]},
    {"key": "second_order_effects", "name": "Second-order effects",
     "idea": "Ask 'and then what?'. The first effect of a change is usually obvious and priced in; the second and "
             "third are where the opportunities and the risks are.",
     "use_when": "Forecasting what a new technology, regulation or price change does to a market.",
     "test": "Write the chain of three effects, and who wins and loses at each step.",
     "misuse": "Stacking speculative steps until the chain proves anything.",
     "signals": ["impact", "consequence", "effect", "what happens", "regulation", "policy", "downstream", "ripple"]},
    {"key": "inversion", "name": "Inversion",
     "idea": "Instead of asking how to succeed, ask what would guarantee failure, then avoid it.",
     "use_when": "Planning, pre-mortems, reviewing a strategy or an investment case.",
     "test": "List the three most likely ways this fails. Does the plan address each?",
     "misuse": "Stopping at the list of failures without changing the plan.",
     "signals": ["risk", "fail", "failure", "pre-mortem", "avoid", "downside", "what could go wrong"]},
    {"key": "platform_dependency", "name": "Platform dependency",
     "idea": "A business that reaches customers through someone else's platform rents its distribution. The platform "
             "can change the rules, raise the toll or compete.",
     "use_when": "Apps on app stores, sellers on marketplaces, sites on search, startups on one model vendor.",
     "test": "What share of customers arrives through the platform, and what is the plan if that halves?",
     "misuse": "Avoiding platforms entirely; they are often the cheapest way to start.",
     "signals": ["app store", "marketplace", "search traffic", "seo", "platform risk", "distribution", "channel",
                 "dependency", "aggregator"]},
    {"key": "capex_cycle", "name": "Capital cycle",
     "idea": "High returns attract capital; capital builds capacity; capacity arrives late and all at once; returns "
             "fall; capital leaves. Supply decisions made today set returns years later.",
     "use_when": "Judging booms in data centres, chips, power, or any build-out financed ahead of demand.",
     "test": "How much capacity is under construction vs the demand that is contracted? Who carries the debt?",
     "misuse": "Calling a top only because spending is large; contracted demand can justify it.",
     "signals": ["capex", "build-out", "data center", "data centre", "boom", "bubble", "overbuild", "debt",
                 "financing", "capacity"]},
    {"key": "unit_economics_first", "name": "Unit economics first",
     "idea": "Growth multiplies the economics of one unit. If one customer, order or task loses money, more of them "
             "lose more.",
     "use_when": "Any growth plan, pricing decision or AI feature with a cost per use.",
     "test": "Contribution per unit after the cost to serve (including AI inference), CAC payback, retention.",
     "misuse": "Using a blended average that hides a loss-making segment.",
     "signals": ["unit economics", "cac", "ltv", "payback", "margin", "pricing", "cost per", "inference cost",
                 "profitab"]},
    {"key": "disruption_from_below", "name": "Disruption from below",
     "idea": "A cheaper, worse product serves customers the leader does not want, improves, and moves up until it is "
             "good enough for the leader's best customers.",
     "use_when": "An incumbent dismisses a cheap new entrant, open-weight models vs frontier, AI vs services firms.",
     "test": "Is the entrant improving faster than customers' needs grow? Is the incumbent's margin structure the reason "
             "it cannot respond?",
     "misuse": "Calling every new competitor disruptive.",
     "signals": ["incumbent", "disrupt", "cheaper", "good enough", "entrant", "low end", "commoditi"]},
    {"key": "aggregation", "name": "Aggregation",
     "idea": "Whoever owns the relationship with demand, with near-zero cost to add users, gains power over the "
             "suppliers who must reach those users through it.",
     "use_when": "Search, feeds, marketplaces, assistants that sit between users and services.",
     "test": "Does supply come to the aggregator on its terms? Does the aggregator's cost per new user approach zero?",
     "misuse": "Calling any marketplace an aggregator when suppliers have alternatives.",
     "signals": ["aggregat", "demand", "assistant", "interface", "front door", "search", "gatekeeper", "intermediary"]},
]
