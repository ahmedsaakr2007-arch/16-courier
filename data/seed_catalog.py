"""Static demo content for ParcelWay."""

BRANCHES = [  # code, name, city, region, kind, lat, lon
    ("CAI", "Cairo Central Hub", "Cairo", "Greater Cairo", "hub", 30.0444, 31.2357),
    ("GIZ", "Giza Station", "Giza", "Greater Cairo", "station", 30.0131, 31.2089),
    ("NSR", "Nasr City Station", "Nasr City", "Greater Cairo", "station", 30.0626, 31.3219),
    ("ALX", "Alexandria Hub", "Alexandria", "Alexandria", "hub", 31.2001, 29.9187),
    ("MNS", "Mansoura Station", "Mansoura", "Delta", "station", 31.0409, 31.3785),
    ("TNT", "Tanta Station", "Tanta", "Delta", "station", 30.7865, 31.0004),
    ("PSD", "Port Said Station", "Port Said", "Canal", "station", 31.2653, 32.3019),
    ("SUZ", "Suez Station", "Suez", "Canal", "station", 29.9668, 32.5498),
    ("AST", "Assiut Hub", "Assiut", "Upper Egypt", "hub", 27.1783, 31.1859),
    ("LXR", "Luxor Station", "Luxor", "Upper Egypt", "station", 25.6872, 32.6396),
    ("ASW", "Aswan Station", "Aswan", "Upper Egypt", "station", 24.0889, 32.8998),
    ("HRG", "Hurghada Station", "Hurghada", "Red Sea", "station", 27.2579, 33.8116),
]
EXTRA_CITIES = [("Maadi", "Greater Cairo"), ("Heliopolis", "Greater Cairo"), ("6th of October", "Greater Cairo"), ("Zagazig", "Delta"), ("Ismailia", "Canal"), ("Damanhour", "Delta"), ("Fayoum", "Upper Egypt")]

SERVICES = [  # code, name, sla, cutoff, multiplier, note
    ("same_day", "Same Day", 0, 14, 1.6, "Inside one city, order before 14:00"),
    ("express", "Express", 1, 18, 1.35, "Next working day between major cities"),
    ("standard", "Standard", 3, 18, 1.0, "Door to door in about 3 working days"),
    ("economy", "Economy", 5, 18, 0.8, "Lowest price, 5 working days"),
]
RATES = {1: (35.0, 4.0), 2: (45.0, 5.0), 3: (60.0, 6.0), 4: (80.0, 8.0)}  # zone: base, per half kilo (standard)
HOLIDAYS = [("2026-12-25", "Christmas (Coptic Jan 7 shifted for demo)"), ("2027-01-07", "Coptic Christmas"), ("2027-01-25", "Revolution Day")]
PROMOS = [("WELCOME10", 10, "2027-12-31", 500), ("SUMMER15", 15, "2027-09-30", 200), ("OLD20", 20, "2025-01-01", 0)]

STAFF = [  # name, role, title, color, branch code
    ("Mariam Fouad", "admin", "Network operations manager", "#4D148C", "CAI"),
    ("Tamer Saad", "hub", "Hub supervisor, Cairo", "#FF6200", "CAI"),
    ("Dalia Wagdy", "hub", "Hub supervisor, Alexandria", "#FF6200", "ALX"),
    ("Ayman Zaki", "hub", "Hub supervisor, Assiut", "#FF6200", "AST"),
]
DRIVERS = [  # name, branch, vehicle kind
    ("Hossam Ragab", "CAI", "van"), ("Karim Lotfy", "CAI", "bike"), ("Walid Shaker", "CAI", "bike"), ("Mostafa Sobhy", "GIZ", "van"), ("Adel Tawfik", "NSR", "bike"),
    ("Samir Barakat", "ALX", "van"), ("Yehia Mansour", "ALX", "bike"), ("Gamal Hafez", "MNS", "van"), ("Nabil Ezzat", "AST", "van"),
]
CUSTOMERS = [  # name, company, account, limit, city
    ("Rania Helmy", "Nile Fashion House", "account", 60000, "Cairo"),
    ("Youssef Amin", "", "cash", 0, "Giza"),
    ("Salma Gaber", "Delta Books", "account", 25000, "Mansoura"),
    ("Hany Mostafa", "Cairo Gadgets", "account", 80000, "Nasr City"),
    ("Layla Samy", "", "cash", 0, "Alexandria"),
    ("Omar Khalil", "Alex Spare Parts", "account", 40000, "Alexandria"),
    ("Nour Abdelrahman", "Glow Cosmetics", "account", 30000, "Maadi"),
    ("Tarek Ashour", "", "cash", 0, "Tanta"),
    ("Dina Fawzy", "Luxor Crafts", "account", 15000, "Luxor"),
    ("Sherif Naguib", "", "cash", 0, "Heliopolis"),
    ("Mona Zayed", "Sweet Box Bakery", "account", 12000, "Cairo"),
    ("Kareem Wahba", "", "cash", 0, "Port Said"),
    ("Heba Lashin", "Assiut Medical Supplies", "account", 35000, "Assiut"),
    ("Ziad Hegazy", "", "cash", 0, "Hurghada"),
]
RECIPIENTS = ["Ahmed Mahmoud", "Fatma Ibrahim", "Mohamed Saad", "Aya Hassan", "Khaled Nabil", "Reem Adel", "Bassem Fahmy", "Nadine Sherif", "Hazem Gad", "Mai Ali", "Ramy Said", "Sara Hosny",
              "Eslam Farag", "Yasmin Zaki", "Mahmoud Reda", "Amira Tarek", "Magdy Younes", "Hala Morsy", "Ibrahim Kamel", "Dalia Nashat"]
STREETS = ["12 Tahrir St", "45 Corniche Rd", "7 El Nasr Rd", "88 Gamal Abdel Nasser St", "3 Salah Salem St", "21 Hassan Maamoun St", "9 El Haram St", "104 Mohamed Naguib Ave", "16 Port Said St", "5 El Geish St", "33 Abbas El Akkad St", "61 Sphinx Sq"]
GOODS = [("clothing", "Winter jackets, 3 pieces", 1.8, (40, 30, 12), 900), ("electronics", "Bluetooth speaker", 1.2, (25, 20, 12), 1800), ("books", "Textbooks, 5 volumes", 3.2, (32, 24, 14), 700),
         ("cosmetics", "Skin care set", 0.8, (22, 16, 10), 650), ("documents", "Contract papers", 0.3, (32, 24, 3), 0), ("spare parts", "Car brake pads", 4.5, (35, 20, 12), 1400),
         ("gifts", "Gift box with ceramics", 2.1, (35, 30, 25), 1200), ("food", "Dry sweets box", 1.5, (30, 25, 10), 300), ("medical", "Blood pressure monitor", 1.0, (24, 18, 10), 1100),
         ("electronics", "Tablet in box", 1.4, (30, 22, 8), 5200), ("clothing", "Kids shoes", 0.9, (30, 20, 12), 550), ("general", "Phone cases, 20 pieces", 1.1, (28, 20, 10), 800)]
MESSAGES = ["Hello, my parcel has been out for delivery since morning. Can you check?", "Can the driver call me before he arrives, please?", "Thank you, received it today.", "I need to change the delivery address of my last shipment."]
FAIL_NOTES = ["Called twice, no answer", "Gate closed", "Wrong building number", "Customer asked for tomorrow"]
CLAIM_TEXT = {"lost": "The parcel has had no scan for days and the recipient is waiting.", "damaged": "The box arrived crushed and the item inside is broken.", "delay": "The parcel arrived much later than the promised date."}
