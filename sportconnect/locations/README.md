Owns geography, map discovery, venues, routes and cached weather:
Province, City, Suburb, Venue, VenueCheckIn, Route, SafetyRating and
WeatherSnapshot. Reads from accounts.User. Other apps store foreign keys to
these models; place_name is a display label.

Facilities are classified as gyms, tracks, pools, parks, sports centres,
studios or other facilities. Suburbs and routes accept one community safety
rating per user via the generic-target SafetyRating model; venue check-ins
are counted without publishing attendee identities.

The Map Explorer displays public, visibility-filtered posts and events,
facilities, routes, radius searches and public athlete profiles with
approximate profile locations only. Profile locations are excluded unless
location sharing and profile-location visibility are explicitly public.
Set GOOGLE_MAPS_API_KEY to enable the interactive marker map; without a key,
the explorer uses a standard Google Maps embed. Route coordinates currently
mark only the route start. Weather shown in maps is the latest cached snapshot,
and coordinate-radius searches also show current conditions from Open-Meteo;
the selected map-center coordinates are sent to that provider.
