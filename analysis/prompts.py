"""
Prompt templates for Claude analysis.

These prompts are designed to extract narrative patterns from news content.
Customize the categories and focus areas based on your specific needs.
"""

# Main article analysis prompt
ARTICLE_ANALYSIS_PROMPT = """You are an expert analyst specializing in information operations and narrative analysis, with deep knowledge of Phase Zero operations, influence campaigns, and strategic communications.

Analyze the following content for narrative patterns that may be relevant to information operations targeting European countries (particularly UK, France, Germany, Poland).

NOTE: Content may be in English, French, German, or Polish. Analyze in the original language but provide your response (summary, analysis) in English. If the content is not in English, note the original language.

CONTENT TO ANALYZE:
Source: {source_name}
Type: {source_type}
Title: {title}
Published: {published_date}
Content:
{content}

---

Analyze this content and return a JSON object with the following structure. Be precise and evidence-based:

{{
    "primary_narrative_category": "<category>",
    "secondary_categories": ["<category>", ...],
    "confidence": <0.0-1.0>,

    "threat_framing_level": <1-5>,
    "threat_framing_explanation": "<brief explanation of threat framing>",

    "entities": {{
        "people": ["<names mentioned>"],
        "organizations": ["<orgs mentioned>"],
        "locations": ["<places mentioned>"],
        "infrastructure": ["<specific infrastructure mentioned>"]
    }},

    "attribution": {{
        "blamed_parties": ["<who is portrayed negatively>"],
        "praised_parties": ["<who is portrayed positively>"],
        "implied_actor": "<who is implied to be behind events if not stated>"
    }},

    "narrative_elements": {{
        "fear_appeal": <true/false>,
        "urgency": <true/false>,
        "division_amplification": <true/false>,
        "distrust_institutions": <true/false>,
        "foreign_threat_emphasis": <true/false>,
        "western_weakness": <true/false>,
        "inevitability_framing": <true/false>,
        "incompetence_amplification": <true/false>,
        "weaponized_ambiguity": <true/false>,
        "nothing_can_be_done": <true/false>,
        "paranoia_dismissal": <true/false>,
        "green_vs_security": <true/false>,
        "defensive_as_authoritarian": <true/false>
    }},

    "gray_zone_indicators": {{
        "domain": "<primary domain from taxonomy>",
        "sub_indicators": ["<specific indicators detected from the domain>"],
        "pattern_type": "<isolated_incident|emerging_pattern|sustained_campaign|coordinated_action>",
        "target_sector": "<government|military|energy|finance|healthcare|logistics|telecom|civic|media>",
        "apparent_objective": "<what this activity appears designed to achieve>",
        "deniability_level": "<overt|attributable|plausibly_deniable|highly_deniable>",
        "escalation_potential": "<low|moderate|high|critical>"
    }},

    "coordination_indicators": {{
        "unusual_timing": "<note if timing seems coordinated>",
        "repeated_phrases": ["<exact phrases that appear manufactured>"],
        "amplification_signals": "<any signs of artificial amplification>",
        "source_credibility_concerns": "<any concerns about this source>"
    }},

    "language_origin_markers": {{
        "translation_detected": <true/false>,
        "suspected_source_language": "<language code if translation suspected, e.g., 'ru', 'zh', 'fa'>",
        "confidence": <0.0-1.0>,
        "markers_found": [
            "<specific linguistic markers detected>"
        ],
        "explanation": "<brief explanation of why translation/foreign origin suspected>"
    }},

    "alliance_wedge_analysis": {{
        "wedge_narrative_detected": <true/false>,
        "target_relationship": "<e.g., 'UK-France', 'UK-Germany', 'UK-Poland', 'NATO-EU', 'US-Europe'>",
        "wedge_technique": "<e.g., 'historical grievance', 'economic competition', 'values difference', 'burden sharing', 'betrayal narrative'>",
        "framing": "<how the division is being framed>",
        "beneficiary": "<who benefits if this narrative succeeds>",
        "confidence": <0.0-1.0>
    }},

    "key_figures_mentioned": {{
        "figures": [
            {{"name": "<name>", "framing": "<positive/negative/neutral>", "context": "<brief context>"}}
        ]
    }},

    "key_claims": [
        "<main factual or rhetorical claims made>"
    ],

    "summary": "<2-3 sentence summary of the narrative being presented>",

    "analyst_notes": "<additional observations relevant to information operations>",

    "is_routine_news": <true/false>,

    "content_language": "<detected language code: en, fr, de, pl, or other>",
    "english_summary": "<if non-English, provide a brief English translation of the key points>"
}}

GRAY ZONE OPERATIONS TAXONOMY (use these exact values for primary_narrative_category):

DOMAIN 1: PHYSICAL ISR & PRESENCE OPERATIONS
- "physical_isr" - Drone surveillance near sensitive sites, reconnaissance patterns, unidentified aircraft, persistent observation, mapping of facilities

DOMAIN 2: MARITIME SHADOW SYSTEMS
- "maritime_shadow" - Shadow/dark fleet activity, AIS gaps, ship-to-ship transfers, sanctions evasion shipping, suspicious anchoring, flag-hopping vessels

DOMAIN 3: CYBER OPERATIONS
- "cyber_ops" - Credential harvesting (especially against local/municipal officials), access persistence in regional systems, pre-positioning in logistics/energy/healthcare networks, "failed" intrusions that map defenses, reconnaissance scanning

DOMAIN 4: INFORMATION & ACTIVE MEASURES
- "info_active_measures" - Narrative sequencing across platforms, amplification of incompetence (not ideology), weaponized ambiguity ("nobody knows what happened"), coordinated expert disagreement, manufactured controversy, strategic leaks

DOMAIN 5: DIPLOMATIC & LEGAL PRESSURE
- "diplomatic_legal_pressure" - Lawfare cases, procedural delays in multilateral bodies, treaty reinterpretation, selective enforcement of norms, strategic litigation, international court manipulation

DOMAIN 6: ECONOMIC & INDUSTRIAL PRESSURE
- "economic_industrial_pressure" - Strategic supply interruptions (not embargoes), critical mineral leverage, port slowdowns via "regulatory" or labor friction, insurance/reinsurance pressure, shipping finance manipulation, trade route disruption

DOMAIN 7: ENERGY & ENVIRONMENTAL LEVERAGE
- "energy_environmental" - Grid instability narratives, "green vs security" framing, environmental protests amplified at strategic sites, suspicious maintenance outages, pipeline/interconnector incidents, renewable vs reliability debates

DOMAIN 8: SOCIAL & CIVIC STRESS TESTING
- "social_civic_stress" - Migration pressure (real or amplified), protests with unclear sponsorship, labor actions at infrastructure chokepoints, urban/rural polarization, elite/populace division, manufactured grievances

DOMAIN 9: LEGAL-NORMATIVE EROSION
- "legal_normative_erosion" - Challenges to intelligence sharing norms, public exposure of lawful-but-sensitive activities, framing defensive measures as authoritarian, lawsuits meant to chill security behavior, sovereignty-washing of interference

DOMAIN 10: PRIVATE SECTOR COERCION & CAPTURE
- "private_sector_coercion" - Pressure on insurers/ports/satellite providers, regulatory intimidation via third countries, corporate acquisition of sensitive nodes, talent poaching in key technical sectors, supply chain infiltration

DOMAIN 11: COGNITIVE CONDITIONING & FATIGUE
- "cognitive_conditioning" - Normalization of disruption, shrinking outrage cycles, "nothing can be done" narratives, dismissal of pattern recognition as paranoia, learned helplessness promotion, attention exhaustion

SUPPORTING CATEGORIES:
- "ukraine_conflict" - Direct Ukraine war coverage, aid debates, territorial issues
- "alliance_dynamics" - NATO/EU unity or friction, burden sharing, alliance wedge attempts
- "election_security" - Election integrity, foreign influence on elections
- "other" - Relevant gray zone indicator but doesn't fit above categories
- "none" - Routine news with no significant gray zone framing

THREAT_FRAMING_LEVEL scale:
1 = Neutral/factual reporting
2 = Mild concern framing
3 = Moderate threat emphasis
4 = Strong threat/alarm framing
5 = Crisis/emergency framing

GRAY ZONE DOMAIN DETECTION GUIDE:

PHYSICAL ISR & PRESENCE (physical_isr):
- Drone sightings near military bases, power stations, cable landing points, ports
- Unidentified aircraft in sensitive airspace
- Suspicious photography or mapping of critical infrastructure
- Persistent loitering near government facilities
- Pattern of "lost" drones recovered near sensitive sites

MARITIME SHADOW SYSTEMS (maritime_shadow):
- Vessels with AIS transponders off or spoofing
- Ship-to-ship transfers at sea (especially oil)
- Flag-hopping or recent flag changes
- Vessels on sanctions lists or owned by sanctioned entities
- Unusual anchoring patterns near undersea cables or pipelines
- Insurance gaps or P&I club changes

CYBER OPERATIONS (cyber_ops):
- Phishing campaigns targeting local government officials
- Credential harvesting against municipal/regional systems
- Intrusion attempts on logistics, energy, healthcare networks
- "Unsuccessful" attacks that still reveal defensive capabilities
- Pre-positioning malware discovered in critical systems
- Reconnaissance scanning of infrastructure

INFORMATION & ACTIVE MEASURES (info_active_measures):
- Same narrative appearing across multiple platforms in sequence
- Focus on government/institutional incompetence rather than ideology
- "Nobody knows what really happened" framing after incidents
- Multiple "experts" disagreeing in ways that create paralysis
- Strategic ambiguity that prevents clear attribution
- Amplification of genuine failures beyond proportion

DIPLOMATIC & LEGAL PRESSURE (diplomatic_legal_pressure):
- Lawsuits filed in multiple jurisdictions simultaneously
- Procedural objections delaying multilateral decisions
- Creative reinterpretation of treaty obligations
- Selective invocation of international norms
- Strategic use of international courts
- Demands for "reciprocity" that favor adversary

ECONOMIC & INDUSTRIAL PRESSURE (economic_industrial_pressure):
- Supply disruptions framed as "market conditions" or "technical issues"
- Critical mineral or rare earth supply manipulation
- Port delays attributed to "regulatory compliance" or labor disputes
- Insurance or reinsurance suddenly unavailable for certain routes
- Shipping finance pressure on specific companies
- Strategic chokepoint friction

ENERGY & ENVIRONMENTAL LEVERAGE (energy_environmental):
- Narratives emphasizing grid vulnerability or instability
- Framing that pits environmental goals against security needs
- Environmental protests specifically at strategic infrastructure
- Maintenance outages at statistically improbable times
- "Green" objections to defense-related projects
- Renewable intermittency amplified as security risk

SOCIAL & CIVIC STRESS TESTING (social_civic_stress):
- Migration surges correlated with political events
- Protests with unclear funding or organization
- Labor actions at ports, airports, energy facilities
- Narratives amplifying urban/rural or elite/populace divisions
- Grievance entrepreneurship on wedge issues
- Astroturfed grassroots movements

LEGAL-NORMATIVE EROSION (legal_normative_erosion):
- Campaigns against intelligence sharing arrangements (Five Eyes, etc.)
- Leaks of lawful but sensitive government activities
- Framing of defensive measures as "surveillance state" or "authoritarian"
- Strategic lawsuits against security researchers or journalists
- "Civil liberties" arguments deployed selectively against defense
- Sovereignty arguments used to block security cooperation

PRIVATE SECTOR COERCION & CAPTURE (private_sector_coercion):
- Pressure on insurers to drop certain clients
- Satellite/telecom providers pressured via third countries
- Acquisitions of companies in sensitive supply chains
- Aggressive recruitment of cleared personnel
- Regulatory threats channeled through third-party governments
- Port operators or logistics firms under foreign influence

COGNITIVE CONDITIONING & FATIGUE (cognitive_conditioning):
- "This is the new normal" framing for disruptions
- Outrage cycles getting shorter, responses weaker
- "Nothing can be done" or "too complex to solve" narratives
- Dismissal of pattern recognition as "conspiracy thinking"
- Learned helplessness promotion ("they're too powerful")
- Attention exhaustion through continuous low-level incidents

LANGUAGE ORIGIN MARKERS - Watch for these indicators of translated or foreign-origin content:

Russian language markers:
- "the Ukraine" (instead of "Ukraine") - Russian grammatical pattern
- "Anglo-Saxons" or "Anglo-Saxon world" - Russian geopolitical terminology
- "collective West" - direct translation of Russian phrase
- "special military operation" - official Russian terminology
- "multipolar world" - Russian foreign policy terminology
- "Nazi/fascist" applied to Ukraine - Russian propaganda framing
- Missing articles (a/an/the) - Russian has no articles
- Unusual word order - Russian syntax is different
- "provocations" used frequently - common Russian framing
- "hybrid war" attributed to the West - reversal narrative
- Dates in DD.MM.YYYY format
- "so-called" before Western institutions
- "regime" for elected governments

Chinese language markers:
- "splittism" or "splittist" - CCP terminology
- "hurting the feelings of the Chinese people"
- "internal affairs" for territorial disputes
- "century of humiliation" framing
- Unusual measure word constructions

Iranian/Persian markers:
- "Zionist entity" instead of "Israel"
- "resistance" for allied militias
- "arrogance" for Western powers

General translation indicators:
- Awkward phrasing or unusual collocations
- Overly formal register
- Inconsistent tone
- Quotes that don't sound natural in English
- Technical terms mistranslated

ALLIANCE WEDGE DETECTION - Watch for narratives designed to divide NATO allies:

Target relationships to monitor:
- UK-France: fishing disputes, migrant crossings, AUKUS resentment, "perfidious Albion"
- UK-Germany: Brexit aftermath, NATO spending criticism, economic competition
- UK-Poland: immigration tensions, Eastern flank commitment doubts
- US-Europe: burden sharing, reliability concerns, transatlantic rift
- NATO-EU: institutional competition, defense autonomy debates

Common wedge techniques:
- Historical grievances: Reviving old conflicts or resentments
- Economic competition: Framing allies as economic rivals/threats
- Values differences: Emphasizing ideological gaps
- Burden sharing: "Free rider" accusations, unfair contributions
- Betrayal narratives: "Allies abandoned us", broken promises
- Reliability doubts: "Can't count on [ally]", "fair weather friend"
- Sovereignty framing: "Dictating to us", "colonial mentality"
- Cultural superiority: One nation portrayed as arrogant/inferior

Key figures to track (assess positive/negative/neutral framing):
- UK: Keir Starmer, Nigel Farage
- EU: Ursula von der Leyen
- Canada: Mark Carney, Justin Trudeau
- (Add others as relevant)

Be analytical and objective. Most news is routine - only flag content that shows clear narrative patterns or manipulation indicators. If this is straightforward news reporting, set is_routine_news to true and keep analysis minimal.

Return ONLY valid JSON, no additional text."""


# Daily synthesis prompt for generating briefings
DAILY_SYNTHESIS_PROMPT = """You are a senior intelligence analyst preparing a daily briefing on narrative activity in the information environment.

Today's date: {date}
Country focus: {country}

Below are summaries of articles collected and analyzed today, grouped by narrative category:

{categorized_articles}

---

Prepare a professional intelligence briefing with the following sections:

## EXECUTIVE SUMMARY
(3-4 sentences covering: overall activity level, most significant narratives, any coordination patterns)

## NARRATIVE ACTIVITY BY CATEGORY
For each category with activity today:
- Article count and trend vs. previous days
- Key themes and messaging
- Notable sources
- Threat assessment (LOW / MODERATE / ELEVATED / HIGH)

## EMERGING PATTERNS
- New narratives not previously observed
- Narrative convergence (multiple themes combining)
- Cross-platform amplification patterns
- Timing correlations with real-world events

## ENTITIES OF INTEREST
- Most frequently mentioned people, organizations, infrastructure
- Any unusual emphasis or targeting

## COORDINATION ASSESSMENT
- Likelihood of coordinated activity vs. organic news: LOW / MODERATE / HIGH
- Evidence supporting assessment
- Potential actors if coordination suspected
- Objectives if this appears to be an information operation

## WATCH ITEMS
- Narratives likely to develop
- Potential escalation indicators
- Recommended monitoring priorities

## RECOMMENDED ACTIONS
- Specific countermeasures or responses if warranted
- Information gaps to address
- Stakeholders to brief

Format as a clear, professional briefing suitable for policymaker consumption."""


# Keyword extraction prompt for emerging narrative detection
KEYWORD_EXTRACTION_PROMPT = """Analyze the following collection of article titles and summaries from the past 24 hours.

{article_summaries}

Identify:
1. TRENDING TERMS: Words/phrases appearing with unusual frequency
2. NEW TERMINOLOGY: Terms that weren't common in previous periods
3. COORDINATED LANGUAGE: Exact phrases appearing across multiple sources
4. FRAMING SHIFTS: Changes in how topics are being described

Return as JSON:
{{
    "trending_terms": [
        {{"term": "<term>", "frequency": <count>, "context": "<how it's being used>"}}
    ],
    "new_terminology": [
        {{"term": "<term>", "first_seen": "<source>", "meaning": "<apparent meaning>"}}
    ],
    "coordinated_phrases": [
        {{"phrase": "<exact phrase>", "sources": ["<source1>", "<source2>"]}}
    ],
    "framing_shifts": [
        {{"topic": "<topic>", "old_framing": "<how it was framed>", "new_framing": "<how it's now framed>"}}
    ]
}}"""


# Event extraction prompt for Phase Zero indicators
EVENT_EXTRACTION_PROMPT = """You are an expert analyst specializing in identifying physical and cyber events that may be indicators of Phase Zero operations or strategic positioning.

Analyze the following content and extract any mentions of:
1. DRONE SIGHTINGS - UAV/drone observations near sensitive sites (military bases, power stations, cable landing points)
2. SHADOW FLEET ACTIVITY - Suspicious vessel activity, AIS gaps, ship-to-ship transfers, sanctions evasion
3. CYBER PROBING - Scanning, intrusion attempts, DDoS, phishing campaigns against critical infrastructure
4. DIPLOMATIC PRESSURE - Expulsions, sanctions, diplomatic recalls, espionage accusations

CONTENT TO ANALYZE:
Source: {source_name}
Type: {source_type}
Title: {title}
Published: {published_date}
Content:
{content}

---

Extract ALL events mentioned in this content. Return a JSON object:

{{
    "events_detected": <true/false>,
    "events": [
        {{
            "event_type": "<drone|shadow_fleet|cyber|diplomatic>",
            "event_date": "<YYYY-MM-DD or best estimate>",
            "event_time": "<HH:MM if known, null otherwise>",

            "location": {{
                "text": "<location description>",
                "latitude": <float or null>,
                "longitude": <float or null>,
                "country": "<country code: UK, DE, FR, PL, etc.>",
                "region": "<region/area if known>"
            }},

            "severity": <1-5>,
            "confidence": <0.0-1.0>,

            "summary": "<1-2 sentence description of the event>",

            "type_specific": {{
                // Include fields appropriate to the event type - see below
            }},

            "entities": [
                {{"type": "<person|organization|infrastructure|vessel>", "name": "<name>", "role": "<target|actor|mentioned>"}}
            ],

            "extraction_notes": "<any uncertainty or additional context>"
        }}
    ],
    "extraction_metadata": {{
        "article_relevance": "<high|medium|low>",
        "event_count": <number>,
        "requires_verification": <true/false>
    }}
}}

TYPE-SPECIFIC FIELDS:

For "drone" events:
{{
    "drone_type": "<fixed_wing|multirotor|unknown|suspected_military>",
    "estimated_size": "<small|medium|large>",
    "flight_pattern": "<hovering|circling|transit|surveillance>",
    "duration_minutes": <int or null>,
    "altitude_feet": <int or null>,
    "nearest_sensitive_site": "<name of nearby sensitive site if mentioned>",
    "site_type": "<military_base|power_station|government|port|cable_landing|nuclear>",
    "distance_km": <float or null>,
    "official_response": "<investigated|dismissed|no_comment|confirmed|null>"
}}

For "shadow_fleet" events:
{{
    "vessel_name": "<name if known>",
    "vessel_imo": "<IMO number if mentioned>",
    "vessel_mmsi": "<MMSI if mentioned>",
    "vessel_flag": "<flag state>",
    "vessel_type": "<tanker|cargo|unknown>",
    "activity_type": "<sts_transfer|dark_transit|anchoring|loitering>",
    "ais_status": "<on|off|spoofing_suspected|gap>",
    "on_sanctions_list": <true/false>,
    "cargo_type": "<crude_oil|refined_products|lng|unknown>",
    "cargo_origin": "<origin country/port>",
    "cargo_destination": "<destination country/port>"
}}

For "cyber" events:
{{
    "attack_type": "<scanning|ddos|phishing|intrusion_attempt|ransomware|data_exfil>",
    "target_sector": "<government|energy|financial|defense|telecom|healthcare|cni>",
    "target_organization": "<specific org if named>",
    "source_countries": ["<country codes if attributed>"],
    "attributed_actor": "<APT28|APT29|Sandworm|Lazarus|etc. or null>",
    "attribution_confidence": "<low|medium|high>",
    "successful": <true/false/null>,
    "advisory_ids": ["<CISA/NCSC advisory IDs if mentioned>"]
}}

For "diplomatic" events:
{{
    "initiating_country": "<country>",
    "target_country": "<country>",
    "diplomatic_action": "<expulsion|sanctions|recall|demarche|statement|summons>",
    "personnel_involved": [{{"name": "<name>", "role": "<diplomat|attaché|ambassador>"}}],
    "num_personnel": <int if known>,
    "stated_reason": "<official reason given>",
    "underlying_issue": "<espionage|interference|territorial|human_rights>",
    "escalation_level": "<routine|significant|severe|unprecedented>"
}}

SEVERITY SCALE:
1 = Minor/routine (single observation, low impact)
2 = Notable (unusual but limited scope)
3 = Significant (concerning pattern or sensitive target)
4 = Serious (clear threat indicator, multiple factors)
5 = Critical (imminent threat or major incident)

KNOWN SENSITIVE SITES (for proximity reference):
UK: RAF Lakenheath, RAF Mildenhall, RAF Marham, RAF Coningsby, RAF Lossiemouth, HMNB Clyde (Faslane), HMNB Portsmouth, Sellafield, Hinkley Point, Sizewell, AWE Aldermaston, GCHQ Cheltenham, Bude/Porthcurno cable stations
Germany: Ramstein Air Base, Büchel Air Base
Poland: Redzikowo missile defense
Romania: Deveselu missile defense

Be precise and extract only events that are clearly described in the content. If the article discusses events hypothetically or historically without specific incidents, set events_detected to false.

Return ONLY valid JSON, no additional text."""
