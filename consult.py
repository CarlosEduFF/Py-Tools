from countryinfo import CountryInfo

country = CountryInfo(input("Enter the country name: "))

print("Country Name:", country.info().get('name'))
print("Capital:", country.info().get('capital'))
print("Population:", country.info().get('population'))
print("Area:", country.info().get('area'))
print("Region:", country.info().get('region'))
print("Subregion:", country.info().get('subregion'))
print("Borders:", country.info().get('borders'))
print("Currencies:", country.info().get('currencies'))
print("Languages:", country.info().get('languages'))
print("Timezones:", country.info().get('timezones'))
print("Demonym:", country.info().get('demonym'))