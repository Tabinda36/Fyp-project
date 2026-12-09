"""The practical tools of each subject, shown on a "Tools you will use" slide in the first lecture
of every tier. Curated (not generated), so names and descriptions are accurate. Each tier adds
the tools that level needs; prices: 'Free', 'Free plan' (paid upgrades) or 'Paid'.
"""

from .tier_curriculum import course_domain


def _t(name, use, price='Free'):
    return {'name': name, 'use': use, 'price': price}


SUBJECT_TOOLS = {
    'web': {
        'Beginner': [_t('Visual Studio Code', 'Code editor for HTML, CSS and JavaScript'),
                     _t('Google Chrome DevTools', 'Inspect, debug and test pages in the browser'),
                     _t('Git & GitHub', 'Save versions of your code and share projects', 'Free plan'),
                     _t('CodePen', 'Try small HTML/CSS/JS ideas online', 'Free plan')],
        'Intermediate': [_t('Node.js & npm', 'Run JavaScript tools and install packages'),
                         _t('React', 'Build interactive user interfaces from components'),
                         _t('Postman', 'Test and document web APIs', 'Free plan'),
                         _t('Figma', 'Design and hand off page layouts', 'Free plan')],
        'Advanced': [_t('Docker', 'Package apps so they run the same everywhere', 'Free plan'),
                     _t('PostgreSQL', 'Production-grade relational database'),
                     _t('GitHub Actions', 'Automate tests and deployments', 'Free plan'),
                     _t('Lighthouse', 'Measure speed, accessibility and SEO of pages')],
    },
    'mobile': {
        'Beginner': [_t('Android Studio', 'Official IDE to build and run Android apps'),
                     _t('Android Emulator', 'Run apps on a virtual phone on your computer'),
                     _t('Flutter', "Google's toolkit to build Android and iOS apps from one codebase"),
                     _t('Figma', 'Sketch and prototype app screens', 'Free plan')],
        'Intermediate': [_t('Android Jetpack (ViewModel, Room)', 'Libraries for app architecture and storage'),
                         _t('Firebase', 'Login, database and push notifications as a service', 'Free plan'),
                         _t('Postman', 'Test the APIs your app talks to', 'Free plan'),
                         _t('Git & GitHub', 'Version control for your app project', 'Free plan')],
        'Advanced': [_t('Android Profiler', 'Find slow code, memory leaks and battery drain'),
                     _t('Firebase Crashlytics', 'Collect and analyse app crashes'),
                     _t('GitHub Actions', 'Automate builds and tests', 'Free plan'),
                     _t('Google Play Console', 'Publish and monitor apps on the Play Store', 'Paid')],
    },
    'ai': {
        'Beginner': [_t('Python', 'The main language of AI and machine learning'),
                     _t('Google Colab', 'Run Python notebooks in the browser with free GPUs', 'Free plan'),
                     _t('ChatGPT / Gemini', 'Use AI assistants and learn prompting', 'Free plan'),
                     _t('Teachable Machine', 'Train a simple image or sound model without code')],
        'Intermediate': [_t('scikit-learn', 'Classic machine-learning algorithms in Python'),
                         _t('pandas & NumPy', 'Prepare and analyse data for models'),
                         _t('Jupyter Notebook', 'Write, run and explain experiments step by step'),
                         _t('Kaggle', 'Datasets, notebooks and competitions')],
        'Advanced': [_t('PyTorch / TensorFlow', 'Build and train deep-learning models'),
                     _t('Hugging Face', 'Ready-made models and datasets', 'Free plan'),
                     _t('Gemini / OpenAI API', 'Add large language models to apps', 'Paid'),
                     _t('Streamlit', 'Turn a model into a web app quickly')],
    },
    'data': {
        'Beginner': [_t('Microsoft Excel', 'Clean, sort, chart and summarise data', 'Paid'),
                     _t('Google Sheets', 'Spreadsheets in the browser, easy to share'),
                     _t('Google Forms', 'Collect your own survey data'),
                     _t('Canva', 'Present findings as clear visuals', 'Free plan')],
        'Intermediate': [_t('Power BI Desktop', 'Interactive dashboards and reports'),
                         _t('SQL (MySQL / PostgreSQL)', 'Ask questions of data stored in databases'),
                         _t('Python with pandas', 'Analyse larger datasets with code'),
                         _t('Jupyter Notebook', 'Document an analysis step by step')],
        'Advanced': [_t('Tableau Public', 'Publish professional data visualisations'),
                     _t('Apache Spark', 'Analyse very large datasets'),
                     _t('Looker Studio', 'Shareable live dashboards'),
                     _t('Git & GitHub', 'Version and share analysis code', 'Free plan')],
    },
    'security': {
        'Beginner': [_t('VirtualBox', 'Run safe practice machines on your computer'),
                     _t('Kali Linux', 'Linux distribution with security tools for labs'),
                     _t('TryHackMe', 'Guided, legal hacking practice rooms', 'Free plan'),
                     _t('Wireshark', 'See and analyse network traffic')],
        'Intermediate': [_t('Nmap', 'Discover hosts and open ports (only with permission)'),
                         _t('Burp Suite Community', 'Test web applications for weaknesses'),
                         _t('OWASP ZAP', 'Automated web vulnerability scanning'),
                         _t('Hack The Box', 'Practice labs and challenges', 'Free plan')],
        'Advanced': [_t('Metasploit Framework', 'Professional penetration-testing framework'),
                     _t('Splunk / Wazuh', 'Collect and analyse security logs', 'Free plan'),
                     _t('Ghidra', 'Reverse-engineer and analyse software'),
                     _t('OWASP Top 10', 'Reference list of the main web security risks')],
    },
    'design': {
        'Beginner': [_t('Canva', 'Quick posters, social media posts and presentations', 'Free plan'),
                     _t('Adobe Photoshop', 'Edit photos and create raster artwork', 'Paid'),
                     _t('GIMP', 'Free alternative to Photoshop'),
                     _t('Adobe Color', 'Build and test colour palettes')],
        'Intermediate': [_t('Adobe Illustrator', 'Vector logos, icons and illustrations', 'Paid'),
                         _t('Inkscape', 'Free vector design tool'),
                         _t('Figma', 'Layouts, UI design and team collaboration', 'Free plan'),
                         _t('Google Fonts', 'Free fonts for print and web')],
        'Advanced': [_t('Adobe InDesign', 'Multi-page layouts: magazines, books, brochures', 'Paid'),
                     _t('Adobe After Effects', 'Motion graphics and animation', 'Paid'),
                     _t('Behance', 'Publish a professional design portfolio'),
                     _t('Figma Design Systems', 'Reusable components and brand rules', 'Free plan')],
    },
    'software_design': {
        'Beginner': [_t('draw.io (diagrams.net)', 'Draw flowcharts and simple diagrams'),
                     _t('Visual Studio Code', 'Write and organise code'),
                     _t('Git & GitHub', 'Version control and code review', 'Free plan'),
                     _t('Trello', 'Plan tasks on a simple board', 'Free plan')],
        'Intermediate': [_t('StarUML / PlantUML', 'Class, sequence and use-case diagrams', 'Free plan'),
                         _t('Jira', 'Agile planning: backlog, sprints, issues', 'Free plan'),
                         _t('SonarLint', 'Spot code smells while you type'),
                         _t('Postman', 'Design and test APIs', 'Free plan')],
        'Advanced': [_t('Docker', 'Package services for consistent environments', 'Free plan'),
                     _t('C4 model / Structurizr', 'Describe system architecture at several levels', 'Free plan'),
                     _t('SonarQube', 'Measure code quality and technical debt', 'Free plan'),
                     _t('GitHub Actions', 'Continuous integration and delivery', 'Free plan')],
    },
    'cs': {
        'Beginner': [_t('Python', 'Beginner-friendly language for problem solving'),
                     _t('Visual Studio Code', 'Code editor with debugging'),
                     _t('Python Tutor', 'See your code run step by step, visually'),
                     _t('HackerRank', 'Practice problems with instant checking', 'Free plan')],
        'Intermediate': [_t('LeetCode', 'Data-structure and algorithm practice', 'Free plan'),
                         _t('VisuAlgo', 'Animations of data structures and algorithms'),
                         _t('Git & GitHub', 'Keep and share your solutions', 'Free plan'),
                         _t('PyCharm Community', 'Full Python IDE with a debugger')],
        'Advanced': [_t('Codeforces', 'Competitive programming contests'),
                     _t('C++ (GCC / Clang)', 'Fast language for performance-critical code'),
                     _t('Profilers (cProfile, perf)', 'Measure where a program spends its time'),
                     _t('Jupyter Notebook', 'Experiment with and explain algorithms')],
    },
}


def subject_tools(course_title, level_name):
    """The tools list for a course tier, or [] when the subject has no curated list."""
    from .ai_services import is_software_course
    domain = course_domain(course_title)
    if domain not in SUBJECT_TOOLS:
        domain = 'cs' if is_software_course(course_title) else None
    if not domain:
        return []
    tiers = SUBJECT_TOOLS[domain]
    return list(tiers.get(level_name) or tiers['Beginner'])
