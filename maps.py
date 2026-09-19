from geopy.geocoders import Nominatim
from geopy.exc import GeocoderServiceError
import folium

geo = Nominatim(user_agent="maps_script_carlos")

try:
    location = geo.geocode("São Paulo, Brazil")
except GeocoderServiceError as e:
    raise SystemExit(f"Erro ao consultar o serviço de geocodificação: {e}")

if location is None:
    raise SystemExit("Endereço não encontrado.")

m = folium.Map(
    location=[location.latitude, location.longitude],
    zoom_start=12,
    tiles="Esri.WorldStreetMap",
)
folium.Marker([location.latitude, location.longitude], popup="São Paulo").add_to(m)

output_path = "mapa.html"
m.save(output_path)
print(f"Mapa salvo em {output_path}")