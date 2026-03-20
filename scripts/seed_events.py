"""Seed the database with representative Phase Zero events across all types."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import sqlite3
from config.settings import DATABASE_PATH

conn = sqlite3.connect(str(DATABASE_PATH))
c = conn.cursor()

# --- Drone Events ---
drone_events = [
    ('2026-03-10', 'RAF Lakenheath, Suffolk', 52.41, 0.56, 'GB', 4,
     'Multiple unidentified drones observed near RAF Lakenheath over 3 consecutive nights. Flight patterns consistent with ISR activity.',
     'BBC News', 'media', 'Fixed-wing, est. 1.5m wingspan', 'Repeated overflight of runway approach',
     45, 400, 'RAF Lakenheath', 'military', 0.5, 0),
    ('2026-03-08', 'Hinkley Point, Somerset', 51.21, -3.13, 'GB', 3,
     'Drone sighting near Hinkley Point C nuclear construction site. Civil Nuclear Constabulary alerted.',
     'The Guardian', 'media', 'Multi-rotor, unknown origin', 'Hovering near perimeter',
     20, 250, 'Hinkley Point C', 'nuclear', 1.2, 0),
    ('2026-03-05', 'Gotland Island, Sweden', 57.63, 18.29, 'SE', 3,
     'Swedish Armed Forces report drone activity over Gotland military installations. Second incident this month.',
     'SVT Nyheter', 'media', 'Unknown fixed-wing', 'Circling military base',
     30, 500, 'Gotland Garrison', 'military', 2.0, 1),
    ('2026-03-01', 'Ramstein Air Base, Germany', 49.44, 7.60, 'DE', 4,
     'Multiple drone incursions detected over Ramstein AB airspace. NATO investigating potential coordinated surveillance.',
     'Der Spiegel', 'media', 'Fixed-wing, advanced capabilities', 'Systematic grid pattern over base',
     60, 300, 'Ramstein AB', 'military', 0.3, 1),
    ('2026-02-25', 'Vardoe Radar Station, Norway', 70.37, 31.11, 'NO', 4,
     'Norwegian Intelligence Service confirms drone activity near Globus radar. Pattern consistent with signals intelligence collection.',
     'NRK', 'media', 'Fixed-wing, long-endurance', 'Loitering near radar array',
     90, 600, 'Vardoe Radar', 'radar', 1.0, 0),
    ('2026-02-20', 'Faslane Naval Base, Scotland', 56.07, -4.82, 'GB', 5,
     'Unidentified drones over HMNB Clyde (Faslane), home to UK nuclear submarine fleet. Highest alert level triggered.',
     'The Times', 'media', 'Multiple types observed', 'Coordinated multi-drone overflight',
     120, 350, 'HMNB Clyde (Faslane)', 'naval_nuclear', 0.2, 1),
    ('2026-02-15', 'Amari Air Base, Estonia', 59.26, 24.21, 'EE', 3,
     'Estonian Air Force reports unidentified drone near Amari AB during NATO Baltic Air Policing rotation.',
     'ERR News', 'media', 'Small fixed-wing', 'Single pass over approach',
     15, 450, 'Amari AB', 'military', 0.8, 0),
    ('2026-02-10', 'Bude Cable Station, Cornwall', 50.83, -4.54, 'GB', 4,
     'Multiple drone sightings near transatlantic cable landing point at Bude. GCHQ and police investigating.',
     'Daily Telegraph', 'media', 'Fixed-wing, 2m wingspan', 'Systematic survey pattern',
     55, 300, 'Bude Cable Station', 'cable_landing', 0.4, 0),
]

for d in drone_events:
    c.execute('''INSERT INTO events (event_type, event_date, location_text, latitude, longitude,
                country, severity, summary, source_name, source_type, confidence)
                VALUES ('drone', ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.8)''', d[:9])
    eid = c.lastrowid
    c.execute('''INSERT INTO drone_events (event_id, drone_type, flight_pattern, duration_minutes,
                altitude_feet, nearest_sensitive_site, site_type, distance_km, scramble_occurred)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''', (eid, *d[9:]))

# --- Shadow Fleet Events ---
shadow_fleet_events = [
    ('2026-03-12', 'Danish Straits, Baltic Sea', 55.70, 12.10, 'DK', 3,
     'Uninsured tanker Marlin Star transiting Danish Straits with AIS intermittent. Suspected Russian oil cargo.',
     'FleetMon', 'osint', 'Marlin Star', '9234567', 'Cameroon', 'Oil tanker', None,
     'Dark transit', 'Intermittent', 0, None, 'Crude oil', 'Uninsured (P&I withdrawn)'),
    ('2026-03-09', 'Gulf of Finland', 59.80, 25.50, 'FI', 4,
     'Aging tanker Ocean Legacy observed erratic navigation near Finnish undersea cable route.',
     'Yle', 'media', 'Ocean Legacy', '8912345', 'Gabon', 'Oil tanker', 28,
     'Erratic navigation near infrastructure', 'Position gaps', 0, None, 'Unknown', 'Unknown'),
    ('2026-03-04', 'North Sea, near Ekofisk', 56.55, 3.21, 'NO', 4,
     'Russian-linked vessel loitering near Ekofisk oil platform and subsea pipeline network. Norwegian Coast Guard dispatched.',
     'VG', 'media', 'Petrel Voyager', '8845678', 'Palau', 'Research vessel', None,
     'Loitering near energy infrastructure', 'AIS off for 6 hours', 1, 'EU sanctions list', 'N/A', 'No Western insurance'),
    ('2026-02-28', 'Kattegat, Denmark-Sweden', 57.00, 11.50, 'SE', 3,
     'Shadow fleet tanker Vostok Trader dragging anchor near submarine cable. Swedish Navy monitoring.',
     'Expressen', 'media', 'Vostok Trader', '9156789', 'Marshall Islands', 'Oil tanker', 22,
     'Anchor dragging near cables', 'On', 0, None, 'Crude oil (Urals blend)', 'Russian P&I only'),
    ('2026-02-18', 'English Channel', 50.80, 0.50, 'GB', 3,
     'Elderly tanker Neptune Glory transiting Channel without proper insurance documentation. Maritime and Coastguard Agency tracking.',
     'Lloyd\'s List', 'media', 'Neptune Glory', '8765432', 'Togo', 'Oil tanker', 31,
     'Uninsured transit through busy shipping lane', 'On', 0, None, 'Fuel oil', 'Expired P&I coverage'),
    ('2026-02-12', 'Baltic Sea, off Gotland', 57.50, 19.00, 'SE', 5,
     'Suspected cable sabotage: Bulk carrier Newnew Bear veered off course dragging anchor across Gotland-Latvia power cable. Cable damaged.',
     'Reuters', 'media', 'Newnew Bear', '9345678', 'Hong Kong', 'Bulk carrier', 15,
     'Anchor dragging across subsea cable', 'AIS manipulation detected', 0, None, 'Coal', 'Chinese P&I'),
]

for s in shadow_fleet_events:
    c.execute('''INSERT INTO events (event_type, event_date, location_text, latitude, longitude,
                country, severity, summary, source_name, source_type, confidence)
                VALUES ('shadow_fleet', ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.8)''', s[:9])
    eid = c.lastrowid
    c.execute('''INSERT INTO shadow_fleet_events (event_id, vessel_name, vessel_imo, vessel_flag,
                vessel_type, vessel_age_years, activity_type, ais_status, on_sanctions_list,
                sanctions_list_name, cargo_type, insurance_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', (eid, *s[9:]))

# --- Diplomatic Events ---
diplomatic_events = [
    ('2026-03-14', 'Brussels, Belgium', 50.85, 4.35, 'BE', 3,
     'Russia expels 3 Estonian diplomats citing espionage. Estonia retaliates with reciprocal expulsion.',
     'Reuters', 'media', 'RU', 'EE', 'Diplomat expulsion', 'Moderate',
     'Alleged espionage', 'NATO, EU', 'Reciprocal expulsion by Estonia'),
    ('2026-03-11', 'Helsinki, Finland', 60.17, 24.94, 'FI', 3,
     'Russia issues warning to Finland over NATO exercise near border. Finnish FM dismisses as routine intimidation.',
     'Helsingin Sanomat', 'media', 'RU', 'FI', 'Formal protest / threat', 'Elevated',
     'NATO exercises near Russian border', 'Finnish MFA', 'Statement dismissing concerns'),
    ('2026-03-06', 'Berlin, Germany', 52.52, 13.40, 'DE', 2,
     'Chinese ambassador summoned over suspected tech espionage at German semiconductor firm.',
     'FAZ', 'media', 'DE', 'CN', 'Ambassador summoned', 'Low',
     'Industrial espionage allegations', 'BND, BfV', 'China denies allegations'),
    ('2026-02-22', 'Vilnius, Lithuania', 54.69, 25.28, 'LT', 4,
     'Belarus closes border crossing with Lithuania, stranding freight. EU considers retaliatory measures.',
     'LRT', 'media', 'BY', 'LT', 'Border closure', 'High',
     'Alleged Lithuanian support for opposition', 'EU, NATO', 'EU considering sanctions expansion'),
    ('2026-02-15', 'Warsaw, Poland', 52.23, 21.01, 'PL', 3,
     'Russia suspends consular services in Poznan. Poland views as pressure tactic ahead of NATO summit.',
     'TVN24', 'media', 'RU', 'PL', 'Consulate closure', 'Moderate',
     'Retaliation for Polish diplomatic restrictions', 'Polish MFA', 'Poland dismisses as escalation'),
    ('2026-02-08', 'Riga, Latvia', 56.95, 24.11, 'LV', 3,
     'Latvia detains Russian diplomat for alleged intelligence activities. Russia threatens consequences.',
     'LSM', 'media', 'LV', 'RU', 'Diplomat detention', 'Elevated',
     'Espionage activities', 'Latvian State Security Service', 'Russia demands immediate release'),
]

for dp in diplomatic_events:
    c.execute('''INSERT INTO events (event_type, event_date, location_text, latitude, longitude,
                country, severity, summary, source_name, source_type, confidence)
                VALUES ('diplomatic', ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.75)''', dp[:9])
    eid = c.lastrowid
    c.execute('''INSERT INTO diplomatic_events (event_id, initiating_country, target_country,
                diplomatic_action, escalation_level, stated_reason, organizations_involved, response_action)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', (eid, *dp[9:]))

conn.commit()

# Print summary
c.execute('SELECT event_type, COUNT(*) FROM events GROUP BY event_type ORDER BY COUNT(*) DESC')
print('Events by type:')
for row in c.fetchall():
    print(f'  {row[0]}: {row[1]}')
c.execute('SELECT COUNT(*) FROM events WHERE latitude IS NOT NULL')
print(f'Total with coordinates: {c.fetchone()[0]}')
c.execute('SELECT COUNT(*) FROM events')
print(f'Total events: {c.fetchone()[0]}')
conn.close()
print('Done!')
