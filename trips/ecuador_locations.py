"""
Provincias y capitales del Ecuador con coordenadas geográficas.
Utilizado por el cliente OSRM para calcular distancias y tiempos de viaje.
"""

ECUADOR_LOCATIONS = [
    {"city": "Quito", "province": "Pichincha", "lat": -0.1807, "lon": -78.4678},
    {"city": "Guayaquil", "province": "Guayas", "lat": -2.1962, "lon": -79.8862},
    {"city": "Cuenca", "province": "Azuay", "lat": -2.9006, "lon": -79.0045},
    {"city": "Ambato", "province": "Tungurahua", "lat": -1.2491, "lon": -78.6168},
    {"city": "Manta", "province": "Manabí", "lat": -0.9621, "lon": -80.7127},
    {"city": "Santo Domingo", "province": "Santo Domingo de los Tsáchilas", "lat": -0.2542, "lon": -79.1753},
    {"city": "Loja", "province": "Loja", "lat": -3.9931, "lon": -79.2042},
    {"city": "Machala", "province": "El Oro", "lat": -3.2586, "lon": -79.9553},
    {"city": "Portoviejo", "province": "Manabí", "lat": -1.0546, "lon": -80.4545},
    {"city": "Esmeraldas", "province": "Esmeraldas", "lat": 0.9592, "lon": -79.6540},
    {"city": "Riobamba", "province": "Chimborazo", "lat": -1.6709, "lon": -78.6546},
    {"city": "Ibarra", "province": "Imbabura", "lat": 0.3514, "lon": -78.1222},
    {"city": "Latacunga", "province": "Cotopaxi", "lat": -0.9353, "lon": -78.6155},
    {"city": "Babahoyo", "province": "Los Ríos", "lat": -1.8019, "lon": -79.5343},
    {"city": "Tulcán", "province": "Carchi", "lat": 0.8117, "lon": -77.7163},
    {"city": "Puyo", "province": "Pastaza", "lat": -1.4857, "lon": -78.0027},
    {"city": "Tena", "province": "Napo", "lat": -0.9890, "lon": -77.8155},
    {"city": "Macas", "province": "Morona Santiago", "lat": -2.3087, "lon": -78.1118},
    {"city": "Zamora", "province": "Zamora Chinchipe", "lat": -4.0692, "lon": -78.9567},
    {"city": "Azogues", "province": "Cañar", "lat": -2.7398, "lon": -78.8486},
    {"city": "Guaranda", "province": "Bolívar", "lat": -1.5925, "lon": -79.0008},
    {"city": "Nueva Loja", "province": "Sucumbíos", "lat": 0.0852, "lon": -76.8953},
    {"city": "Puerto Francisco de Orellana", "province": "Orellana", "lat": -0.4671, "lon": -76.9871},
    {"city": "Santa Elena", "province": "Santa Elena", "lat": -2.2262, "lon": -80.8587},
]

CIUDADES_CHOICES = [(loc["city"], f"{loc['city']} — {loc['province']}") for loc in ECUADOR_LOCATIONS]


def get_coordinates(city_name):
    for loc in ECUADOR_LOCATIONS:
        if loc["city"].lower() == city_name.lower():
            return loc["lat"], loc["lon"]
    return None, None
