"""Verified Andhra Pradesh Municipal Corporations, Municipalities & Ward Master Dataset.

Mapped strictly to the official 26 Andhra Pradesh districts (CDMA AP / ap.gov.in).
- Existing Kuppam Municipality (code: KPM) and its existing wards/complaints/users are always preserved.
- Official electoral ward counts are seeded strictly as numbered divisions (e.g. 'Ward 1'..'Ward 50')
  without inventing fake locality names.
- Municipalities without a pre-verified ward count leave ward_count=None so authorized administrators
  can configure their official wards cleanly via the Admin / Super-Admin APIs.
- Alluri Sitharama Raju is a predominantly tribal agency district with 0 notified municipalities/corporations.
"""

from app.extensions import db
from app.models import (
    DEFAULT_HIERARCHY_LABELS,
    DEFAULT_SLA_CONFIG,
    Department,
    Municipality,
    RegionWard,
)
from app.utils.ap_districts import FIXED_COUNTRY, FIXED_STATE
from app.utils.geo import compute_bbox_from_radius


# Each entry:
#   name, code, municipality_type, district, city, center_lat, center_lng, radius_km, ward_count (int|None)
AP_MASTER_MUNICIPALITIES: list[dict] = [
    # 1. Alluri Sitharama Raju — 0 notified municipalities (tribal agency district)

    # 2. Anakapalli
    {"name": "Anakapalli (GVMC Zone)", "code": "AKP", "municipality_type": "municipality", "district": "Anakapalli", "city": "Anakapalli", "center_lat": 17.6913, "center_lng": 83.0039, "radius_km": 15.0, "ward_count": None},
    {"name": "Narsipatnam Municipality", "code": "NSP", "municipality_type": "municipality", "district": "Anakapalli", "city": "Narsipatnam", "center_lat": 17.6673, "center_lng": 82.6122, "radius_km": 12.0, "ward_count": None},
    {"name": "Elamanchili Municipality", "code": "ELM", "municipality_type": "municipality", "district": "Anakapalli", "city": "Elamanchili", "center_lat": 17.5515, "center_lng": 82.8576, "radius_km": 12.0, "ward_count": None},

    # 3. Ananthapuramu
    {"name": "Anantapur Municipal Corporation", "code": "ATP", "municipality_type": "municipal_corporation", "district": "Ananthapuramu", "city": "Ananthapuramu", "center_lat": 14.6819, "center_lng": 77.6006, "radius_km": 18.0, "ward_count": 50},
    {"name": "Guntakal Municipality", "code": "GTL", "municipality_type": "municipality", "district": "Ananthapuramu", "city": "Guntakal", "center_lat": 15.1665, "center_lng": 77.3769, "radius_km": 12.0, "ward_count": None},
    {"name": "Tadipatri Municipality", "code": "TDP", "municipality_type": "municipality", "district": "Ananthapuramu", "city": "Tadipatri", "center_lat": 14.9068, "center_lng": 78.0099, "radius_km": 12.0, "ward_count": None},
    {"name": "Rayadurg Municipality", "code": "RDG", "municipality_type": "municipality", "district": "Ananthapuramu", "city": "Rayadurg", "center_lat": 14.6967, "center_lng": 76.8543, "radius_km": 10.0, "ward_count": None},
    {"name": "Gooty Municipality", "code": "GTY", "municipality_type": "municipality", "district": "Ananthapuramu", "city": "Gooty", "center_lat": 15.1189, "center_lng": 77.6383, "radius_km": 10.0, "ward_count": None},
    {"name": "Kalyandurgam Municipality", "code": "KLD", "municipality_type": "municipality", "district": "Ananthapuramu", "city": "Kalyandurgam", "center_lat": 14.5504, "center_lng": 77.1120, "radius_km": 10.0, "ward_count": None},

    # 4. Annamayya
    {"name": "Madanapalle Municipality", "code": "MPL", "municipality_type": "municipality", "district": "Annamayya", "city": "Madanapalle", "center_lat": 13.5503, "center_lng": 78.5029, "radius_km": 14.0, "ward_count": None},
    {"name": "Rayachoty Municipality", "code": "RCY", "municipality_type": "municipality", "district": "Annamayya", "city": "Rayachoty", "center_lat": 14.0581, "center_lng": 78.7517, "radius_km": 12.0, "ward_count": None},
    {"name": "Rajampet Municipality", "code": "RJP", "municipality_type": "municipality", "district": "Annamayya", "city": "Rajampet", "center_lat": 14.1950, "center_lng": 79.1583, "radius_km": 12.0, "ward_count": None},
    {"name": "B. Kothakota Nagar Panchayat", "code": "BKK", "municipality_type": "nagar_panchayat", "district": "Annamayya", "city": "B. Kothakota", "center_lat": 13.6579, "center_lng": 78.2683, "radius_km": 10.0, "ward_count": None},

    # 5. Bapatla
    {"name": "Bapatla Municipality", "code": "BPT", "municipality_type": "municipality", "district": "Bapatla", "city": "Bapatla", "center_lat": 15.9044, "center_lng": 80.4675, "radius_km": 12.0, "ward_count": None},
    {"name": "Chirala Municipality", "code": "CRL", "municipality_type": "municipality", "district": "Bapatla", "city": "Chirala", "center_lat": 15.8240, "center_lng": 80.3522, "radius_km": 12.0, "ward_count": None},
    {"name": "Repalle Municipality", "code": "RPL", "municipality_type": "municipality", "district": "Bapatla", "city": "Repalle", "center_lat": 16.0172, "center_lng": 80.8295, "radius_km": 10.0, "ward_count": None},

    # 6. Chittoor (KPM preserved untouched!)
    {"name": "Kuppam Municipality", "code": "KPM", "municipality_type": "municipality", "district": "Chittoor", "city": "Kuppam", "center_lat": 12.7488, "center_lng": 78.3422, "radius_km": 18.0, "ward_count": None, "preserve_existing_wards": True},
    {"name": "Chittoor Municipal Corporation", "code": "CTR", "municipality_type": "municipal_corporation", "district": "Chittoor", "city": "Chittoor", "center_lat": 13.2172, "center_lng": 79.1003, "radius_km": 16.0, "ward_count": 50},
    {"name": "Palamaner Municipality", "code": "PLM", "municipality_type": "municipality", "district": "Chittoor", "city": "Palamaner", "center_lat": 13.2007, "center_lng": 78.7495, "radius_km": 12.0, "ward_count": None},
    {"name": "Punganur Municipality", "code": "PGN", "municipality_type": "municipality", "district": "Chittoor", "city": "Punganur", "center_lat": 13.3667, "center_lng": 78.5833, "radius_km": 12.0, "ward_count": None},
    {"name": "Nagari Municipality", "code": "NGR", "municipality_type": "municipality", "district": "Chittoor", "city": "Nagari", "center_lat": 13.3182, "center_lng": 79.5858, "radius_km": 12.0, "ward_count": None},

    # 7. Dr. B. R. Ambedkar Konaseema
    {"name": "Amalapuram Municipality", "code": "AMP", "municipality_type": "municipality", "district": "Dr. B. R. Ambedkar Konaseema", "city": "Amalapuram", "center_lat": 16.5787, "center_lng": 82.0061, "radius_km": 12.0, "ward_count": None},
    {"name": "Mandapeta Municipality", "code": "MDP", "municipality_type": "municipality", "district": "Dr. B. R. Ambedkar Konaseema", "city": "Mandapeta", "center_lat": 16.8639, "center_lng": 81.9289, "radius_km": 10.0, "ward_count": None},
    {"name": "Ramachandrapuram Municipality", "code": "RCP", "municipality_type": "municipality", "district": "Dr. B. R. Ambedkar Konaseema", "city": "Ramachandrapuram", "center_lat": 16.8359, "center_lng": 82.0282, "radius_km": 10.0, "ward_count": None},
    {"name": "Mummidivaram Nagar Panchayat", "code": "MMD", "municipality_type": "nagar_panchayat", "district": "Dr. B. R. Ambedkar Konaseema", "city": "Mummidivaram", "center_lat": 16.6471, "center_lng": 82.1135, "radius_km": 10.0, "ward_count": None},

    # 8. East Godavari
    {"name": "Rajamahendravaram Municipal Corporation", "code": "RJM", "municipality_type": "municipal_corporation", "district": "East Godavari", "city": "Rajamahendravaram", "center_lat": 17.0005, "center_lng": 81.8040, "radius_km": 18.0, "ward_count": 50},
    {"name": "Kovvur Municipality", "code": "KVR", "municipality_type": "municipality", "district": "East Godavari", "city": "Kovvur", "center_lat": 17.0185, "center_lng": 81.7279, "radius_km": 10.0, "ward_count": None},
    {"name": "Nidadavole Municipality", "code": "NDV", "municipality_type": "municipality", "district": "East Godavari", "city": "Nidadavole", "center_lat": 16.9061, "center_lng": 81.6695, "radius_km": 10.0, "ward_count": None},

    # 9. Eluru
    {"name": "Eluru Municipal Corporation", "code": "ELR", "municipality_type": "municipal_corporation", "district": "Eluru", "city": "Eluru", "center_lat": 16.7107, "center_lng": 81.0952, "radius_km": 16.0, "ward_count": 50},
    {"name": "Jangareddygudem Municipality", "code": "JRG", "municipality_type": "municipality", "district": "Eluru", "city": "Jangareddygudem", "center_lat": 17.1162, "center_lng": 81.2923, "radius_km": 12.0, "ward_count": None},
    {"name": "Nuzvid Municipality", "code": "NZD", "municipality_type": "municipality", "district": "Eluru", "city": "Nuzvid", "center_lat": 16.7881, "center_lng": 80.8466, "radius_km": 12.0, "ward_count": None},
    {"name": "Chintalapudi Nagar Panchayat", "code": "CHP", "municipality_type": "nagar_panchayat", "district": "Eluru", "city": "Chintalapudi", "center_lat": 17.0680, "center_lng": 80.9888, "radius_km": 10.0, "ward_count": None},

    # 10. Guntur
    {"name": "Guntur Municipal Corporation", "code": "GNT", "municipality_type": "municipal_corporation", "district": "Guntur", "city": "Guntur", "center_lat": 16.3067, "center_lng": 80.4365, "radius_km": 20.0, "ward_count": 57},
    {"name": "Mangalagiri-Tadepalli Municipal Corporation", "code": "MTMC", "municipality_type": "municipal_corporation", "district": "Guntur", "city": "Mangalagiri", "center_lat": 16.4307, "center_lng": 80.5525, "radius_km": 16.0, "ward_count": 50},
    {"name": "Tenali Municipality", "code": "TNL", "municipality_type": "municipality", "district": "Guntur", "city": "Tenali", "center_lat": 16.2430, "center_lng": 80.6400, "radius_km": 12.0, "ward_count": None},
    {"name": "Ponnur Municipality", "code": "PNR", "municipality_type": "municipality", "district": "Guntur", "city": "Ponnur", "center_lat": 16.0688, "center_lng": 80.5515, "radius_km": 10.0, "ward_count": None},

    # 11. Kakinada (KMC officially has 50 divisions!)
    {"name": "Kakinada Municipal Corporation", "code": "KKD", "municipality_type": "municipal_corporation", "district": "Kakinada", "city": "Kakinada", "center_lat": 16.9891, "center_lng": 82.2475, "radius_km": 18.0, "ward_count": 50},
    {"name": "Peddapuram Municipality", "code": "PDP", "municipality_type": "municipality", "district": "Kakinada", "city": "Peddapuram", "center_lat": 17.0772, "center_lng": 82.1381, "radius_km": 10.0, "ward_count": None},
    {"name": "Pithapuram Municipality", "code": "PTP", "municipality_type": "municipality", "district": "Kakinada", "city": "Pithapuram", "center_lat": 17.1166, "center_lng": 82.2535, "radius_km": 10.0, "ward_count": None},
    {"name": "Samalkot Municipality", "code": "SLK", "municipality_type": "municipality", "district": "Kakinada", "city": "Samalkot", "center_lat": 17.0531, "center_lng": 82.1695, "radius_km": 10.0, "ward_count": None},
    {"name": "Tuni Municipality", "code": "TNI", "municipality_type": "municipality", "district": "Kakinada", "city": "Tuni", "center_lat": 17.3587, "center_lng": 82.5484, "radius_km": 12.0, "ward_count": None},
    {"name": "Gollaprolu Nagar Panchayat", "code": "GLP", "municipality_type": "nagar_panchayat", "district": "Kakinada", "city": "Gollaprolu", "center_lat": 17.1570, "center_lng": 82.2889, "radius_km": 10.0, "ward_count": None},
    {"name": "Yeleswaram Nagar Panchayat", "code": "YLS", "municipality_type": "nagar_panchayat", "district": "Kakinada", "city": "Yeleswaram", "center_lat": 17.2833, "center_lng": 82.1000, "radius_km": 10.0, "ward_count": None},

    # 12. Krishna
    {"name": "Machilipatnam Municipal Corporation", "code": "MTM", "municipality_type": "municipal_corporation", "district": "Krishna", "city": "Machilipatnam", "center_lat": 16.1875, "center_lng": 81.1389, "radius_km": 16.0, "ward_count": 50},
    {"name": "Gudivada Municipality", "code": "GDV", "municipality_type": "municipality", "district": "Krishna", "city": "Gudivada", "center_lat": 16.4345, "center_lng": 80.9927, "radius_km": 12.0, "ward_count": None},
    {"name": "Pedana Municipality", "code": "PDN", "municipality_type": "municipality", "district": "Krishna", "city": "Pedana", "center_lat": 16.2564, "center_lng": 81.1506, "radius_km": 10.0, "ward_count": None},
    {"name": "Vuyyuru Municipality", "code": "VYR", "municipality_type": "municipality", "district": "Krishna", "city": "Vuyyuru", "center_lat": 16.3653, "center_lng": 80.8442, "radius_km": 10.0, "ward_count": None},
    {"name": "YSR Tadigadapa Municipality", "code": "TDG", "municipality_type": "municipality", "district": "Krishna", "city": "Tadigadapa", "center_lat": 16.4800, "center_lng": 80.6900, "radius_km": 10.0, "ward_count": None},

    # 13. Kurnool
    {"name": "Kurnool Municipal Corporation", "code": "KNL", "municipality_type": "municipal_corporation", "district": "Kurnool", "city": "Kurnool", "center_lat": 15.8281, "center_lng": 78.0373, "radius_km": 18.0, "ward_count": 52},
    {"name": "Adoni Municipality", "code": "ADN", "municipality_type": "municipality", "district": "Kurnool", "city": "Adoni", "center_lat": 15.6279, "center_lng": 77.2750, "radius_km": 12.0, "ward_count": None},
    {"name": "Yemmiganur Municipality", "code": "YMG", "municipality_type": "municipality", "district": "Kurnool", "city": "Yemmiganur", "center_lat": 15.7330, "center_lng": 77.4820, "radius_km": 10.0, "ward_count": None},

    # 14. Nandyal
    {"name": "Nandyal Municipality", "code": "NDL", "municipality_type": "municipality", "district": "Nandyal", "city": "Nandyal", "center_lat": 15.4777, "center_lng": 78.4873, "radius_km": 14.0, "ward_count": None},
    {"name": "Dhone Municipality", "code": "DHN", "municipality_type": "municipality", "district": "Nandyal", "city": "Dhone", "center_lat": 15.4170, "center_lng": 77.8736, "radius_km": 10.0, "ward_count": None},
    {"name": "Nandikotkur Municipality", "code": "NDK", "municipality_type": "municipality", "district": "Nandyal", "city": "Nandikotkur", "center_lat": 15.8594, "center_lng": 78.2631, "radius_km": 10.0, "ward_count": None},
    {"name": "Atmakur (Nandyal) Municipality", "code": "ATKNDL", "municipality_type": "municipality", "district": "Nandyal", "city": "Atmakur", "center_lat": 15.8814, "center_lng": 78.5877, "radius_km": 10.0, "ward_count": None},
    {"name": "Allagadda Municipality", "code": "ALG", "municipality_type": "municipality", "district": "Nandyal", "city": "Allagadda", "center_lat": 15.1304, "center_lng": 78.5082, "radius_km": 10.0, "ward_count": None},

    # 15. NTR
    {"name": "Vijayawada Municipal Corporation", "code": "VJA", "municipality_type": "municipal_corporation", "district": "NTR", "city": "Vijayawada", "center_lat": 16.5062, "center_lng": 80.6480, "radius_km": 22.0, "ward_count": 64},
    {"name": "Jaggaiahpet Municipality", "code": "JGP", "municipality_type": "municipality", "district": "NTR", "city": "Jaggaiahpet", "center_lat": 16.8919, "center_lng": 80.0977, "radius_km": 12.0, "ward_count": None},
    {"name": "Nandigama Municipality", "code": "NDG", "municipality_type": "municipality", "district": "NTR", "city": "Nandigama", "center_lat": 16.7745, "center_lng": 80.2896, "radius_km": 10.0, "ward_count": None},
    {"name": "Tiruvuru Municipality", "code": "TVR", "municipality_type": "municipality", "district": "NTR", "city": "Tiruvuru", "center_lat": 17.0978, "center_lng": 80.6061, "radius_km": 10.0, "ward_count": None},

    # 16. Palnadu
    {"name": "Narasaraopet Municipality", "code": "NRT", "municipality_type": "municipality", "district": "Palnadu", "city": "Narasaraopet", "center_lat": 16.2351, "center_lng": 80.0490, "radius_km": 12.0, "ward_count": None},
    {"name": "Chilakaluripet Municipality", "code": "CPT", "municipality_type": "municipality", "district": "Palnadu", "city": "Chilakaluripet", "center_lat": 16.0892, "center_lng": 80.1672, "radius_km": 12.0, "ward_count": None},
    {"name": "Sattenapalle Municipality", "code": "STP", "municipality_type": "municipality", "district": "Palnadu", "city": "Sattenapalle", "center_lat": 16.3962, "center_lng": 80.1497, "radius_km": 10.0, "ward_count": None},
    {"name": "Vinukonda Municipality", "code": "VKD", "municipality_type": "municipality", "district": "Palnadu", "city": "Vinukonda", "center_lat": 16.0537, "center_lng": 79.7406, "radius_km": 10.0, "ward_count": None},
    {"name": "Macherla Municipality", "code": "MCL", "municipality_type": "municipality", "district": "Palnadu", "city": "Macherla", "center_lat": 16.4760, "center_lng": 79.4394, "radius_km": 10.0, "ward_count": None},
    {"name": "Piduguralla Municipality", "code": "PGR", "municipality_type": "municipality", "district": "Palnadu", "city": "Piduguralla", "center_lat": 16.4730, "center_lng": 79.8879, "radius_km": 10.0, "ward_count": None},

    # 17. Parvathipuram Manyam
    {"name": "Parvathipuram Municipality", "code": "PVP", "municipality_type": "municipality", "district": "Parvathipuram Manyam", "city": "Parvathipuram", "center_lat": 18.7834, "center_lng": 83.4256, "radius_km": 12.0, "ward_count": None},
    {"name": "Salur Municipality", "code": "SLR", "municipality_type": "municipality", "district": "Parvathipuram Manyam", "city": "Salur", "center_lat": 18.5167, "center_lng": 83.2000, "radius_km": 10.0, "ward_count": None},
    {"name": "Palakonda Nagar Panchayat", "code": "PKD", "municipality_type": "nagar_panchayat", "district": "Parvathipuram Manyam", "city": "Palakonda", "center_lat": 18.6003, "center_lng": 83.7519, "radius_km": 10.0, "ward_count": None},

    # 18. Prakasam
    {"name": "Ongole Municipal Corporation", "code": "OGL", "municipality_type": "municipal_corporation", "district": "Prakasam", "city": "Ongole", "center_lat": 15.5057, "center_lng": 80.0499, "radius_km": 16.0, "ward_count": 50},
    {"name": "Markapur Municipality", "code": "MKP", "municipality_type": "municipality", "district": "Prakasam", "city": "Markapur", "center_lat": 15.7350, "center_lng": 79.2704, "radius_km": 10.0, "ward_count": None},
    {"name": "Giddalur Nagar Panchayat", "code": "GDL", "municipality_type": "nagar_panchayat", "district": "Prakasam", "city": "Giddalur", "center_lat": 15.3782, "center_lng": 78.9261, "radius_km": 10.0, "ward_count": None},
    {"name": "Kanigiri Municipality", "code": "KNG", "municipality_type": "municipality", "district": "Prakasam", "city": "Kanigiri", "center_lat": 15.4050, "center_lng": 79.5122, "radius_km": 10.0, "ward_count": None},
    {"name": "Chimakurthy Nagar Panchayat", "code": "CMK", "municipality_type": "nagar_panchayat", "district": "Prakasam", "city": "Chimakurthy", "center_lat": 15.5818, "center_lng": 79.8691, "radius_km": 10.0, "ward_count": None},

    # 19. Sri Potti Sriramulu Nellore
    {"name": "Nellore Municipal Corporation", "code": "NLR", "municipality_type": "municipal_corporation", "district": "Sri Potti Sriramulu Nellore", "city": "Nellore", "center_lat": 14.4426, "center_lng": 79.9865, "radius_km": 18.0, "ward_count": 54},
    {"name": "Kavali Municipality", "code": "KVL", "municipality_type": "municipality", "district": "Sri Potti Sriramulu Nellore", "city": "Kavali", "center_lat": 14.9132, "center_lng": 79.9930, "radius_km": 12.0, "ward_count": None},
    {"name": "Kandukur Municipality", "code": "KDK", "municipality_type": "municipality", "district": "Sri Potti Sriramulu Nellore", "city": "Kandukur", "center_lat": 15.2155, "center_lng": 79.9041, "radius_km": 10.0, "ward_count": None},
    {"name": "Atmakur (Nellore) Municipality", "code": "ATKNLR", "municipality_type": "municipality", "district": "Sri Potti Sriramulu Nellore", "city": "Atmakur", "center_lat": 14.6114, "center_lng": 79.6270, "radius_km": 10.0, "ward_count": None},
    {"name": "Allur Nagar Panchayat", "code": "ALR", "municipality_type": "nagar_panchayat", "district": "Sri Potti Sriramulu Nellore", "city": "Allur", "center_lat": 14.6960, "center_lng": 80.0628, "radius_km": 10.0, "ward_count": None},

    # 20. Sri Sathya Sai
    {"name": "Hindupur Municipality", "code": "HDP", "municipality_type": "municipality", "district": "Sri Sathya Sai", "city": "Hindupur", "center_lat": 13.8223, "center_lng": 77.4926, "radius_km": 12.0, "ward_count": None},
    {"name": "Dharmavaram Municipality", "code": "DMM", "municipality_type": "municipality", "district": "Sri Sathya Sai", "city": "Dharmavaram", "center_lat": 14.4137, "center_lng": 77.7215, "radius_km": 12.0, "ward_count": None},
    {"name": "Kadiri Municipality", "code": "KDR", "municipality_type": "municipality", "district": "Sri Sathya Sai", "city": "Kadiri", "center_lat": 14.1119, "center_lng": 78.1613, "radius_km": 12.0, "ward_count": None},
    {"name": "Puttaparthi Nagar Panchayat", "code": "PPR", "municipality_type": "nagar_panchayat", "district": "Sri Sathya Sai", "city": "Puttaparthi", "center_lat": 14.1652, "center_lng": 77.8117, "radius_km": 10.0, "ward_count": None},
    {"name": "Penukonda Nagar Panchayat", "code": "PNK", "municipality_type": "nagar_panchayat", "district": "Sri Sathya Sai", "city": "Penukonda", "center_lat": 14.0844, "center_lng": 77.5931, "radius_km": 10.0, "ward_count": None},

    # 21. Srikakulam
    {"name": "Srikakulam Municipal Corporation", "code": "SKL", "municipality_type": "municipal_corporation", "district": "Srikakulam", "city": "Srikakulam", "center_lat": 18.2949, "center_lng": 83.8938, "radius_km": 16.0, "ward_count": 50},
    {"name": "Amadalavalasa Municipality", "code": "AMD", "municipality_type": "municipality", "district": "Srikakulam", "city": "Amadalavalasa", "center_lat": 18.4136, "center_lng": 83.9038, "radius_km": 10.0, "ward_count": None},
    {"name": "Ichchapuram Municipality", "code": "ICP", "municipality_type": "municipality", "district": "Srikakulam", "city": "Ichchapuram", "center_lat": 19.1135, "center_lng": 84.6873, "radius_km": 10.0, "ward_count": None},
    {"name": "Palasa-Kasibugga Municipality", "code": "PLS", "municipality_type": "municipality", "district": "Srikakulam", "city": "Palasa", "center_lat": 18.7726, "center_lng": 84.4102, "radius_km": 12.0, "ward_count": None},

    # 22. Tirupati
    {"name": "Tirupati Municipal Corporation", "code": "TPT", "municipality_type": "municipal_corporation", "district": "Tirupati", "city": "Tirupati", "center_lat": 13.6288, "center_lng": 79.4192, "radius_km": 18.0, "ward_count": 50},
    {"name": "Srikalahasti Municipality", "code": "SKH", "municipality_type": "municipality", "district": "Tirupati", "city": "Srikalahasti", "center_lat": 13.7498, "center_lng": 79.6984, "radius_km": 12.0, "ward_count": None},
    {"name": "Gudur Municipality", "code": "GDR", "municipality_type": "municipality", "district": "Tirupati", "city": "Gudur", "center_lat": 14.1503, "center_lng": 79.8495, "radius_km": 12.0, "ward_count": None},
    {"name": "Sullurpeta Municipality", "code": "SLP", "municipality_type": "municipality", "district": "Tirupati", "city": "Sullurpeta", "center_lat": 13.7000, "center_lng": 80.0200, "radius_km": 10.0, "ward_count": None},
    {"name": "Naidupeta Municipality", "code": "NDP", "municipality_type": "municipality", "district": "Tirupati", "city": "Naidupeta", "center_lat": 13.9046, "center_lng": 79.8986, "radius_km": 10.0, "ward_count": None},
    {"name": "Venkatagiri Municipality", "code": "VKG", "municipality_type": "municipality", "district": "Tirupati", "city": "Venkatagiri", "center_lat": 13.9598, "center_lng": 79.5835, "radius_km": 10.0, "ward_count": None},
    {"name": "Puttur Municipality", "code": "PTR", "municipality_type": "municipality", "district": "Tirupati", "city": "Puttur", "center_lat": 13.4419, "center_lng": 79.5531, "radius_km": 10.0, "ward_count": None},

    # 23. Visakhapatnam (GVMC officially has 98 wards!)
    {"name": "Greater Visakhapatnam Municipal Corporation (GVMC)", "code": "GVMC", "municipality_type": "municipal_corporation", "district": "Visakhapatnam", "city": "Visakhapatnam", "center_lat": 17.6868, "center_lng": 83.2185, "radius_km": 30.0, "ward_count": 98},

    # 24. Vizianagaram
    {"name": "Vizianagaram Municipal Corporation", "code": "VZM", "municipality_type": "municipal_corporation", "district": "Vizianagaram", "city": "Vizianagaram", "center_lat": 18.1067, "center_lng": 83.3956, "radius_km": 16.0, "ward_count": 50},
    {"name": "Bobbili Municipality", "code": "BBL", "municipality_type": "municipality", "district": "Vizianagaram", "city": "Bobbili", "center_lat": 18.5730, "center_lng": 83.3563, "radius_km": 10.0, "ward_count": None},
    {"name": "Rajam Municipality", "code": "RZM", "municipality_type": "municipality", "district": "Vizianagaram", "city": "Rajam", "center_lat": 18.4480, "center_lng": 83.6615, "radius_km": 10.0, "ward_count": None},
    {"name": "Nellimarla Nagar Panchayat", "code": "NLM", "municipality_type": "nagar_panchayat", "district": "Vizianagaram", "city": "Nellimarla", "center_lat": 18.1651, "center_lng": 83.4375, "radius_km": 10.0, "ward_count": None},

    # 25. West Godavari
    {"name": "Bhimavaram Municipality", "code": "BVM", "municipality_type": "municipality", "district": "West Godavari", "city": "Bhimavaram", "center_lat": 16.5449, "center_lng": 81.5212, "radius_km": 14.0, "ward_count": None},
    {"name": "Tadepalligudem Municipality", "code": "TPG", "municipality_type": "municipality", "district": "West Godavari", "city": "Tadepalligudem", "center_lat": 16.8147, "center_lng": 81.5270, "radius_km": 12.0, "ward_count": None},
    {"name": "Tanuku Municipality", "code": "TNK", "municipality_type": "municipality", "district": "West Godavari", "city": "Tanuku", "center_lat": 16.7541, "center_lng": 81.6819, "radius_km": 10.0, "ward_count": None},
    {"name": "Palakollu Municipality", "code": "PKL", "municipality_type": "municipality", "district": "West Godavari", "city": "Palakollu", "center_lat": 16.5171, "center_lng": 81.7248, "radius_km": 10.0, "ward_count": None},
    {"name": "Narsapur Municipality", "code": "NRS", "municipality_type": "municipality", "district": "West Godavari", "city": "Narsapur", "center_lat": 16.4335, "center_lng": 81.6966, "radius_km": 10.0, "ward_count": None},
    {"name": "Akiveedu Nagar Panchayat", "code": "AKV", "municipality_type": "nagar_panchayat", "district": "West Godavari", "city": "Akiveedu", "center_lat": 16.5831, "center_lng": 81.3778, "radius_km": 10.0, "ward_count": None},

    # 26. YSR Kadapa
    {"name": "Kadapa Municipal Corporation", "code": "KDP", "municipality_type": "municipal_corporation", "district": "YSR Kadapa", "city": "Kadapa", "center_lat": 14.4673, "center_lng": 78.8242, "radius_km": 18.0, "ward_count": 50},
    {"name": "Proddatur Municipality", "code": "PDT", "municipality_type": "municipality", "district": "YSR Kadapa", "city": "Proddatur", "center_lat": 14.7502, "center_lng": 78.5481, "radius_km": 12.0, "ward_count": None},
    {"name": "Pulivendula Municipality", "code": "PVL", "municipality_type": "municipality", "district": "YSR Kadapa", "city": "Pulivendula", "center_lat": 14.4216, "center_lng": 78.2266, "radius_km": 12.0, "ward_count": None},
    {"name": "Badvel Municipality", "code": "BVL", "municipality_type": "municipality", "district": "YSR Kadapa", "city": "Badvel", "center_lat": 14.7429, "center_lng": 79.0513, "radius_km": 10.0, "ward_count": None},
    {"name": "Mydukur Municipality", "code": "MDK", "municipality_type": "municipality", "district": "YSR Kadapa", "city": "Mydukur", "center_lat": 14.7240, "center_lng": 78.7327, "radius_km": 10.0, "ward_count": None},
    {"name": "Jammalamadugu Municipality", "code": "JMD", "municipality_type": "municipality", "district": "YSR Kadapa", "city": "Jammalamadugu", "center_lat": 14.8469, "center_lng": 78.3821, "radius_km": 10.0, "ward_count": None},
    {"name": "Yerraguntla Nagar Panchayat", "code": "YRG", "municipality_type": "nagar_panchayat", "district": "YSR Kadapa", "city": "Yerraguntla", "center_lat": 14.6368, "center_lng": 78.5370, "radius_km": 10.0, "ward_count": None},
]


def _slugify(value: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")


DEFAULT_CIVIC_DEPTS = [
    ("Roads and Potholes", "roads"),
    ("Electricity and Streetlights", "electricity"),
    ("Water Supply", "water-supply"),
    ("Garbage and Sanitation", "sanitation"),
    ("Drainage and Sewage", "drainage"),
    ("Public Infrastructure", "infrastructure"),
    ("Parks and Public Spaces", "parks"),
    ("Other Municipal Services", "other-services"),
]


def seed_ap_geographical_master(seed_departments: bool = True) -> dict:
    """Idempotently populate verified Andhra Pradesh municipalities and official ward counts.

    Never deletes existing users, complaints, departments, or Kuppam's existing custom wards.
    """
    created_munis = 0
    created_wards = 0
    created_depts = 0

    for item in AP_MASTER_MUNICIPALITIES:
        muni = Municipality.query.filter_by(code=item["code"]).first()
        if not muni:
            bbox = compute_bbox_from_radius(item["center_lat"], item["center_lng"], item["radius_km"])
            muni = Municipality(
                name=item["name"],
                slug=_slugify(item["name"]),
                code=item["code"],
                municipality_type=item["municipality_type"],
                country=FIXED_COUNTRY,
                state=FIXED_STATE,
                district=item["district"],
                city=item["city"],
                center_lat=item["center_lat"],
                center_lng=item["center_lng"],
                radius_km=item["radius_km"],
                min_lat=bbox["min_lat"],
                max_lat=bbox["max_lat"],
                min_lng=bbox["min_lng"],
                max_lng=bbox["max_lng"],
                hierarchy_labels=list(DEFAULT_HIERARCHY_LABELS),
                sla_config=dict(DEFAULT_SLA_CONFIG),
                is_active=True,
            )
            db.session.add(muni)
            db.session.flush()
            created_munis += 1
        else:
            # Ensure existing AP municipality stays active and accurately mapped to its district
            muni.country = FIXED_COUNTRY
            muni.state = FIXED_STATE
            muni.district = item["district"]
            muni.is_active = True

        # Seed official numbered wards ONLY when ward_count is verified and not preserving legacy KPM wards
        if item.get("ward_count") and not item.get("preserve_existing_wards"):
            existing_names = {
                w.name for w in RegionWard.query.filter_by(municipality_id=muni.id).all()
            }
            for num in range(1, int(item["ward_count"]) + 1):
                wname = f"Ward {num}"
                if wname not in existing_names:
                    db.session.add(
                        RegionWard(
                            municipality_id=muni.id,
                            name=wname,
                            code=f"{muni.code}-W{num:02d}",
                            zone_type="ward",
                            center_lat=muni.center_lat,
                            center_lng=muni.center_lng,
                            is_active=True,
                        )
                    )
                    created_wards += 1

        # Seed standard municipal departments for newly onboarded AP bodies (skip if already has depts)
        if seed_departments and Department.query.filter_by(municipality_id=muni.id).count() == 0:
            for dname, dsuffix in DEFAULT_CIVIC_DEPTS:
                db.session.add(
                    Department(
                        municipality_id=muni.id,
                        name=dname,
                        slug=f"{muni.code.lower()}-{dsuffix}",
                        description=f"{dname} division for {muni.name}.",
                        is_active=True,
                    )
                )
                created_depts += 1

    db.session.commit()
    return {
        "total_master_municipalities": len(AP_MASTER_MUNICIPALITIES),
        "created_municipalities": created_munis,
        "created_wards": created_wards,
        "created_departments": created_depts,
    }
