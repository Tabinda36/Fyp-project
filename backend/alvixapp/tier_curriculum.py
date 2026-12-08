"""University profiles and course-specific topics for the three course tiers.

Tiers are benchmarked against the top three universities of the QS World University Rankings
2027, one per country:
- Beginner     -> ETH Zurich (Switzerland)
- Intermediate -> Imperial College London (United Kingdom)
- Advanced     -> MIT (United States)

`TIER_PROFILES` describes how each university teaches; it feeds the AI prompts and the
deterministic fallback text. `DOMAIN_TIER_TOPICS` gives every subject area its own topics per
tier, so a Graphic Design course never gets programming topics and the three tiers never repeat
each other. Pure computer-science courses keep `ai_services.UNIVERSITY_LEVEL_TOPICS`.
"""
import re

TIER_ORDER = ('Beginner', 'Intermediate', 'Advanced')

TIER_PROFILES = {
    'Beginner': {
        'university': 'ETH Zurich',
        'country': 'Switzerland',
        'qs_rank': 8,
        'scope': 'foundations',
        'approach': (
            "ETH Zurich's rigorous introductory style: precise definitions, first principles, small and "
            "correct building blocks, careful step-by-step reasoning and hand-worked examples before tools."
        ),
        'overview_focus': 'precise first-principles foundations and careful step-by-step practice',
    },
    'Intermediate': {
        'university': 'Imperial College London',
        'country': 'United Kingdom',
        'qs_rank': 2,
        'scope': 'methods, analysis and applied engineering',
        'approach': (
            "Imperial College London's applied-engineering style: structured methods and techniques, "
            "measuring and comparing alternatives, analysing quality and efficiency, and applying them to "
            "realistic engineering problems."
        ),
        'overview_focus': 'structured methods, analysis of alternatives and applied engineering problems',
    },
    'Advanced': {
        'university': 'MIT',
        'country': 'United States',
        'qs_rank': 1,
        'scope': 'advanced systems, scale, automation and AI',
        'approach': (
            "MIT's systems-and-research style: advanced techniques, systems at real scale, performance and "
            "reliability, automation and AI integration, and an open-ended production-grade capstone."
        ),
        'overview_focus': 'advanced techniques, production scale, automation and AI integration',
    },
}


def tier_profile(level_name):
    return TIER_PROFILES.get(level_name, TIER_PROFILES['Beginner'])


def tier_scope_summary():
    """One line naming all three tiers, for prompts that must keep tiers apart."""
    return '; '.join(
        f"{lvl}: {TIER_PROFILES[lvl]['university']} ({TIER_PROFILES[lvl]['country']}) - {TIER_PROFILES[lvl]['scope']}"
        for lvl in TIER_ORDER
    )


def _t(title, *bullets):
    return {'title': title, 'bullets': list(bullets)}


DOMAIN_TIER_TOPICS = {
    'web': {
        'Beginner': [
            _t("How the Web Works: Browsers, HTTP & URLs",
               "What happens between typing a URL and seeing a page", "Requests, responses and status codes",
               "Clients, servers and the role of DNS", "Inspecting traffic with browser developer tools"),
            _t("Semantic HTML & Accessible Page Structure",
               "Headings, lists, links, images and forms", "Choosing the right semantic element",
               "Accessibility basics: labels, alt text and keyboard use", "Validating markup and fixing errors"),
            _t("CSS Foundations: Box Model, Flexbox & Responsive Layout",
               "Selectors, specificity and the cascade", "The box model: margin, border, padding",
               "Flexbox and Grid for page layout", "Media queries for mobile-first design"),
            _t("JavaScript Basics & the DOM",
               "Variables, functions and control flow in JavaScript", "Selecting and changing DOM elements",
               "Handling clicks, input and form events", "Debugging with the browser console"),
        ],
        'Intermediate': [
            _t("Component-Based Front Ends & State Management",
               "Breaking a UI into reusable components", "Props, state and one-way data flow",
               "Client-side routing between views", "Comparing local, shared and server state"),
            _t("REST API Design & Server-Side Routing",
               "Designing resources, endpoints and HTTP verbs", "Controllers, middleware and request validation",
               "Consistent error responses and status codes", "Documenting and testing an API"),
            _t("Relational Data Modelling with an ORM",
               "Designing tables, keys and relationships", "Normalisation and avoiding duplicate data",
               "Writing efficient queries and avoiding N+1 problems", "Migrations that keep existing data safe"),
            _t("Authentication, Security & Automated Testing",
               "Sessions, tokens and password hashing", "Preventing XSS, CSRF and SQL injection",
               "Unit and integration tests for routes and models", "Measuring and improving page performance"),
        ],
        'Advanced': [
            _t("Scalable Web Architecture & Caching",
               "Stateless servers behind a load balancer", "HTTP, CDN and application-level caching",
               "Background jobs and message queues", "Designing for millions of requests"),
            _t("Real-Time Features & Distributed Data",
               "WebSockets and server-sent events", "Read replicas, sharding and consistency trade-offs",
               "Idempotent APIs and retry-safe operations", "Event-driven integrations between services"),
            _t("Cloud Deployment, CI/CD & Observability",
               "Containers and reproducible builds", "Automated pipelines from commit to production",
               "Logs, metrics, tracing and alerting", "Zero-downtime deployments and rollbacks"),
            _t("AI-Powered Web Applications & Production Capstone",
               "Calling AI models safely from a web backend", "Streaming AI responses to the browser",
               "Cost, latency and fallback strategies", "Shipping a production-grade full-stack capstone"),
        ],
    },
    'mobile': {
        'Beginner': [
            _t("Mobile Platforms & App Anatomy",
               "Android, iOS and cross-platform frameworks", "Screens, navigation and the app lifecycle",
               "Setting up an emulator and running a first app", "How apps are installed and updated"),
            _t("Building Layouts & UI Widgets",
               "Text, buttons, images and lists", "Layout containers for different screen sizes",
               "Touch input and gestures", "Platform design guidelines for usable screens"),
            _t("App Logic, Events & Navigation",
               "Handling taps, input and simple validation", "Passing data between screens",
               "Basic state inside a screen", "Debugging with logs and breakpoints"),
            _t("Local Storage & a First Complete App",
               "Saving settings and small data on the device", "Reading and writing local files safely",
               "Handling permissions correctly", "Building and testing a small complete app"),
        ],
        'Intermediate': [
            _t("App Architecture: MVVM & State Management",
               "Separating UI, state and data layers", "View models and observable state",
               "Dependency injection for testable code", "Comparing architecture patterns"),
            _t("Networking, REST APIs & Offline Data",
               "Calling REST APIs and parsing JSON", "Error handling, timeouts and retries",
               "Caching responses in a local database", "Offline-first data synchronisation"),
            _t("Performance, Memory & Battery Optimisation",
               "Measuring frame rate and startup time", "Avoiding memory leaks",
               "Efficient lists and image loading", "Reducing battery and data usage"),
            _t("Testing & Debugging Mobile Apps",
               "Unit tests for view models and logic", "UI tests on emulators and devices",
               "Crash reports and reproducing bugs", "Accessibility checks on mobile"),
        ],
        'Advanced': [
            _t("Scalable Mobile Architecture & Modularisation",
               "Feature modules and clean boundaries", "Shared code across Android and iOS",
               "Background work and scheduling", "Designing apps that scale with large teams"),
            _t("Security, Privacy & Secure Storage",
               "Encrypted storage and secure key handling", "Certificate pinning and secure networking",
               "Privacy rules and user consent", "Protecting apps from reverse engineering"),
            _t("On-Device AI & Smart Features",
               "Running ML models on the device", "Camera, speech and text intelligence",
               "Balancing on-device and cloud inference", "Measuring model speed and accuracy"),
            _t("Release Engineering, Analytics & Capstone",
               "Automated builds and store releases", "Feature flags, analytics and crash monitoring",
               "Staged rollouts and A/B tests", "Shipping a production-grade mobile capstone"),
        ],
    },
    'ai': {
        'Beginner': [
            _t("What AI Is: Concepts, History & Ethics",
               "AI, machine learning and deep learning explained", "Where AI is used in everyday life",
               "Bias, fairness and responsible use", "Limits of current AI systems"),
            _t("Data, Features & Simple Models",
               "How data becomes features", "Training and test data", "Linear regression by hand",
               "Measuring error in a simple model"),
            _t("Supervised Learning Foundations",
               "Classification versus regression", "Decision trees and k-nearest neighbours",
               "Overfitting and underfitting", "Accuracy, precision and recall"),
            _t("Automation Basics with Scripts & Tools",
               "Finding repetitive tasks worth automating", "Writing simple automation scripts",
               "Using no-code automation tools", "Checking automated results for mistakes"),
        ],
        'Intermediate': [
            _t("Model Training, Validation & Tuning",
               "Cross-validation and model selection", "Hyperparameter tuning methods",
               "Regularisation to prevent overfitting", "Comparing models with the right metrics"),
            _t("Neural Networks & Deep Learning",
               "Neurons, layers and activation functions", "Backpropagation and gradient descent",
               "Convolutional networks for images", "Training with a deep learning framework"),
            _t("Natural Language Processing & Embeddings",
               "Tokenisation and text cleaning", "Word and sentence embeddings",
               "Text classification and sentiment analysis", "Evaluating language models"),
            _t("Automation Pipelines & Workflow Engineering",
               "Designing reliable automation workflows", "Scheduling, triggers and retries",
               "Data pipelines that feed models", "Monitoring automated jobs"),
        ],
        'Advanced': [
            _t("Large Language Models & Prompt Engineering",
               "How transformers and attention work", "Prompt design and structured outputs",
               "Fine-tuning versus prompting", "Evaluating LLM answers at scale"),
            _t("Retrieval-Augmented Generation & Vector Search",
               "Embedding documents into a vector index", "Retrieval, ranking and grounding answers",
               "Reducing hallucinations with citations", "Measuring retrieval quality"),
            _t("AI Agents & Intelligent Automation",
               "Tool-using agents and planning loops", "Guardrails, permissions and human review",
               "Multi-step automation with error recovery", "Cost and latency control"),
            _t("MLOps, Deployment & AI Capstone",
               "Serving models behind an API", "Monitoring drift and model quality",
               "Versioning data, models and prompts", "Shipping a production AI capstone"),
        ],
    },
    'data': {
        'Beginner': [
            _t("Data Literacy & Types of Data",
               "Structured and unstructured data", "Numerical, categorical and time data",
               "Asking clear questions of a dataset", "Where data comes from and its limits"),
            _t("Spreadsheets & Data Cleaning Basics",
               "Sorting, filtering and formulas", "Finding missing and duplicate values",
               "Standardising formats and text", "Documenting every cleaning step"),
            _t("Descriptive Statistics",
               "Mean, median and mode", "Spread: range, variance and standard deviation",
               "Percentages, ratios and growth rates", "Reading a frequency table"),
            _t("Basic Charts & Data Storytelling",
               "Choosing bar, line or scatter charts", "Labelling axes and titles clearly",
               "Avoiding misleading charts", "Presenting one clear finding"),
        ],
        'Intermediate': [
            _t("SQL for Analysis",
               "SELECT, filtering and sorting", "Joins across related tables",
               "Grouping and aggregate functions", "Window functions for running totals"),
            _t("Data Wrangling with Python & pandas",
               "Loading CSV, Excel and database data", "Reshaping, merging and grouping data",
               "Handling dates and missing values", "Writing reusable cleaning functions"),
            _t("Inferential Statistics & Hypothesis Testing",
               "Sampling and confidence intervals", "t-tests and chi-square tests",
               "Correlation versus causation", "A/B test design and analysis"),
            _t("Dashboards & Business Intelligence",
               "Defining KPIs that matter", "Building interactive dashboards",
               "Filters, drill-downs and comparisons", "Turning insights into recommendations"),
        ],
        'Advanced': [
            _t("Predictive Analytics & Machine Learning",
               "Regression and classification for business problems", "Feature engineering from raw data",
               "Model evaluation and explainability", "Forecasting time series"),
            _t("Big Data Processing & Data Pipelines",
               "Distributed processing with Spark", "Batch versus streaming data",
               "ETL and ELT pipeline design", "Data quality checks in pipelines"),
            _t("Data Warehousing & Governance",
               "Star schemas and dimensional modelling", "Cloud data warehouses",
               "Data privacy, security and compliance", "Lineage and documentation at scale"),
            _t("AI-Assisted Analytics & Capstone",
               "Using AI to explore and summarise data", "Validating AI-generated insights",
               "Automated reporting workflows", "An end-to-end analytics capstone"),
        ],
    },
    'security': {
        'Beginner': [
            _t("Security Foundations & the CIA Triad",
               "Confidentiality, integrity and availability", "Threats, vulnerabilities and risk",
               "Common attacks: phishing, malware, weak passwords", "Laws, ethics and authorised testing only"),
            _t("Networking Basics for Security",
               "IP addresses, ports and protocols", "How TCP/IP and DNS work",
               "Reading traffic with a packet analyser", "Firewalls and network segments"),
            _t("Operating Systems & Linux Command Line",
               "Files, users and permissions", "Processes and services",
               "Essential shell commands", "System logs and where to find them"),
            _t("Authentication & Cryptography Basics",
               "Password storage and hashing", "Symmetric and asymmetric encryption",
               "Certificates and HTTPS", "Multi-factor authentication"),
        ],
        'Intermediate': [
            _t("Reconnaissance & Vulnerability Assessment",
               "Scoping an authorised engagement", "Scanning hosts and services",
               "Ranking vulnerabilities by risk", "Writing clear findings"),
            _t("Web Application Security Testing",
               "The OWASP Top 10", "Testing for injection and broken access control",
               "Session and authentication flaws", "Verifying fixes"),
            _t("Network Defence & Hardening",
               "Secure configuration baselines", "Intrusion detection signatures",
               "Patch management", "Least privilege and segmentation"),
            _t("Security Monitoring & Incident Response",
               "Collecting and correlating logs", "Triage of security alerts",
               "Containment and recovery steps", "Post-incident review"),
        ],
        'Advanced': [
            _t("Advanced Penetration Testing in Lab Environments",
               "Exploit chains in a controlled lab", "Privilege escalation techniques and defences",
               "Pivoting across segmented networks", "Professional reporting to clients"),
            _t("Threat Hunting & Digital Forensics",
               "Memory and disk forensics", "Hunting with threat intelligence",
               "Timeline reconstruction", "Preserving evidence correctly"),
            _t("Cloud & Zero-Trust Security Architecture",
               "Identity-centred access", "Securing cloud workloads and secrets",
               "Infrastructure-as-code security reviews", "Continuous compliance"),
            _t("AI in Security & Red/Blue Team Capstone",
               "Machine learning for anomaly detection", "Attacks against AI systems",
               "Automating detection and response", "A full red/blue team capstone exercise"),
        ],
    },
    'design': {
        'Beginner': [
            _t("Elements & Principles of Design",
               "Line, shape, space and texture", "Balance, contrast and alignment",
               "Visual hierarchy and focal points", "Analysing good and bad designs"),
            _t("Colour Theory",
               "The colour wheel and colour harmonies", "Contrast and readability",
               "Colour psychology and meaning", "Building a simple palette"),
            _t("Typography Fundamentals",
               "Typefaces, fonts and families", "Pairing heading and body fonts",
               "Size, spacing and line length", "Readable text on screen and print"),
            _t("Tools of the Trade: Raster & Vector Basics",
               "Raster versus vector graphics", "Layers, selections and masks",
               "The pen tool and basic shapes", "Exporting files in the right format"),
        ],
        'Intermediate': [
            _t("Layout Systems & Grids",
               "Column grids and margins", "Spacing systems and rhythm",
               "Designing for print and screen sizes", "Comparing layout alternatives"),
            _t("Brand Identity & Logo Design",
               "Researching a brand and its audience", "Sketching and refining logo concepts",
               "Building a brand style guide", "Presenting concepts to a client"),
            _t("Image Editing, Retouching & Compositing",
               "Non-destructive editing workflows", "Colour correction and retouching",
               "Combining images into one composition", "Preparing images for web and print"),
            _t("UI Design & Design Critique",
               "Designing app and web screens", "Usability and accessibility checks",
               "Running a structured design critique", "Iterating from feedback"),
        ],
        'Advanced': [
            _t("Design Systems & Scalable Components",
               "Tokens for colour, type and spacing", "Reusable components and variants",
               "Documenting a design system", "Keeping large teams consistent"),
            _t("Motion Graphics & Interaction Design",
               "Principles of animation", "Micro-interactions and transitions",
               "Prototyping interactions", "Motion for brand storytelling"),
            _t("Generative AI in the Design Workflow",
               "Using AI image tools responsibly", "Prompting for style and composition",
               "Copyright, ethics and originality", "Blending AI output with hand craft"),
            _t("Professional Portfolio & Client Capstone",
               "Running a real client brief", "Production-ready print and digital files",
               "Case studies that show process", "Presenting a professional portfolio"),
        ],
    },
    'software_design': {
        'Beginner': [
            _t("Software Design Foundations",
               "What good design means: readable, changeable, correct", "Requirements and use cases",
               "Abstraction and modularity", "Reading and sketching simple diagrams"),
            _t("Object-Oriented Principles",
               "Classes, objects and responsibilities", "Encapsulation and information hiding",
               "Inheritance versus composition", "Modelling a small domain"),
            _t("UML & Modelling Basics",
               "Class diagrams", "Sequence diagrams", "Use-case diagrams",
               "Turning a diagram into code structure"),
            _t("Clean Code & Refactoring Basics",
               "Naming, small functions and comments", "Spotting code smells",
               "Safe refactoring steps", "Unit tests as a safety net"),
        ],
        'Intermediate': [
            _t("SOLID Principles",
               "Single responsibility and open/closed", "Liskov substitution",
               "Interface segregation and dependency inversion", "Applying SOLID to existing code"),
            _t("Design Patterns",
               "Creational patterns: factory, builder, singleton", "Structural patterns: adapter, facade, decorator",
               "Behavioural patterns: strategy, observer, command", "Choosing and comparing patterns"),
            _t("Layered Architecture & Domain Modelling",
               "Presentation, domain and data layers", "Domain-driven design basics",
               "Repositories and services", "Measuring coupling and cohesion"),
            _t("Testable Design & Quality Analysis",
               "Dependency injection for testing", "Test doubles and test pyramids",
               "Static analysis and code metrics", "Design reviews"),
        ],
        'Advanced': [
            _t("Distributed & Microservice Architecture",
               "Monoliths versus microservices", "Service boundaries and contracts",
               "Communication: synchronous versus asynchronous", "Data ownership across services"),
            _t("Event-Driven Systems & Resilience Patterns",
               "Events, queues and streams", "Sagas and eventual consistency",
               "Circuit breakers, retries and timeouts", "Designing for failure"),
            _t("Architecture for Scale, Cloud & AI",
               "Scalability and performance trade-offs", "Cloud-native architecture",
               "Integrating AI services into a system design", "Cost-aware architecture"),
            _t("Architecture Decisions & Capstone",
               "Architecture decision records", "Evaluating quality attributes",
               "Evolving legacy systems", "A full system-design capstone"),
        ],
    },
}

GENERIC_TIER_HEADS = {
    'Beginner': [
        ("Introduction to", "What {c} is and why it matters", "Key terms used in {c}",
         "Tools and materials a beginner needs", "A first simple worked example"),
        ("Core Building Blocks of", "The basic ideas every {c} learner must know", "How the building blocks fit together",
         "Step-by-step guided practice", "Checking your own work for mistakes"),
        ("First Hands-On Practice in", "A small guided exercise in {c}", "Following a method carefully",
         "Recording what you did and why", "Common beginner mistakes and fixes"),
        ("Good Habits & Foundations Review in", "Safe and correct practice in {c}", "Building a study routine",
         "Reviewing the foundations", "A short foundations project"),
    ],
    'Intermediate': [
        ("Core Methods & Techniques in", "The main methods professionals use in {c}", "When to choose each method",
         "Comparing methods on the same task", "Practising each technique"),
        ("Planning & Structuring Work in", "Breaking a {c} task into stages", "Planning time and resources",
         "Organising work so others can follow it", "Reviewing a plan before starting"),
        ("Analysing & Improving Results in", "Measuring quality in {c}", "Finding the cause of weak results",
         "Improving work step by step", "Getting and using feedback"),
        ("Applied Project in", "A realistic {c} problem", "Applying several methods together",
         "Documenting decisions", "Presenting the results"),
    ],
    'Advanced': [
        ("Advanced Techniques in", "Expert-level techniques in {c}", "Handling complex and unusual cases",
         "Combining techniques creatively", "Current research and trends"),
        ("Professional Standards & Scale in", "Industry standards for {c}", "Quality at a professional scale",
         "Working with teams and clients", "Ethics and responsibility"),
        ("Technology, Automation & AI in", "Digital tools that change {c}", "Automating repetitive work",
         "Using AI tools responsibly", "Measuring the impact of new tools"),
        ("Capstone & Portfolio in", "Planning an independent {c} capstone", "Delivering professional-quality work",
         "Evaluating the outcome critically", "Presenting a portfolio piece"),
    ],
}


# Order matters: the first match wins. 'cs' = keep the existing computer-science tier topics.
DOMAIN_RULES = [
    ('cs', r'data\s*structure|algorithm'),
    ('software_design', r'software\s*(design|architecture|engineering)|design\s*pattern|\bsda\b'),
    ('web', r'\bweb\b|full[\s-]*stack|front[\s-]*end|back[\s-]*end|\bhtml\b|javascript|react|django'),
    ('mobile', r'mobile|android|\bios\b|flutter|kotlin|swift|react\s*native|app(lication)?\s*development'),
    ('ai', r'artificial\s*intelligence|\bai\b|machine\s*learning|deep\s*learning|automation|neural|\bllm'),
    ('data', r'data\s*analy|analytics|data\s*scien|statistic|business\s*intelligence|\bexcel\b|power\s*bi|\bdata\b'),
    ('security', r'cyber|security|hacking|penetration|forensic'),
    ('design', r'graphic|\bui\b|\bux\b|design|photoshop|illustrat|figma'),
    ('cs', r'python|java|programming|coding|\bcode\b|software|comput|c\+\+|developer|\bsystems?\b'),
]


def course_domain(course_title):
    """Subject area of a course title: a DOMAIN_TIER_TOPICS key, 'cs', or None (generic)."""
    text = (course_title or '').lower()
    for domain, pattern in DOMAIN_RULES:
        if re.search(pattern, text):
            return domain
    return None


def generic_tier_topics(course_title, level_name):
    course = (course_title or 'this course').strip()
    heads = GENERIC_TIER_HEADS.get(level_name, GENERIC_TIER_HEADS['Beginner'])
    return [
        {'title': f"{head} {course}", 'bullets': [b.format(c=course) for b in bullets]}
        for head, *bullets in heads
    ]


def domain_tier_topics(course_title, level_name):
    """Course-specific topics for one tier, or None when the course is pure computer science
    (the caller then uses the computer-science tier topics)."""
    level = level_name if level_name in TIER_PROFILES else 'Beginner'
    domain = course_domain(course_title)
    if domain == 'cs':
        return None
    if domain in DOMAIN_TIER_TOPICS:
        return [dict(t, bullets=list(t['bullets'])) for t in DOMAIN_TIER_TOPICS[domain][level]]
    return generic_tier_topics(course_title, level)
