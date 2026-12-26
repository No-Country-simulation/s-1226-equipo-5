// IANA tzdb zone.tab, grouped by country. Territories are listed separately.
const groups: [string, string][] = [
  ["VE", "America/Caracas"], ["CO", "America/Bogota"],
  ["MX", "America/Mexico_City America/Cancun America/Merida America/Monterrey America/Matamoros America/Chihuahua America/Ciudad_Juarez America/Ojinaga America/Mazatlan America/Bahia_Banderas America/Hermosillo America/Tijuana"],
  ["AR", "America/Argentina/Buenos_Aires America/Argentina/Cordoba America/Argentina/Salta America/Argentina/Jujuy America/Argentina/Tucuman America/Argentina/Catamarca America/Argentina/La_Rioja America/Argentina/San_Juan America/Argentina/Mendoza America/Argentina/San_Luis America/Argentina/Rio_Gallegos America/Argentina/Ushuaia"],
  ["ES", "Europe/Madrid Africa/Ceuta Atlantic/Canary"],
  ["PT", "Europe/Lisbon Atlantic/Madeira Atlantic/Azores"],
  ["CL", "America/Santiago America/Coyhaique America/Punta_Arenas Pacific/Easter"],
  ["US", "America/New_York America/Detroit America/Kentucky/Louisville America/Kentucky/Monticello America/Indiana/Indianapolis America/Indiana/Vincennes America/Indiana/Winamac America/Indiana/Marengo America/Indiana/Petersburg America/Indiana/Vevay America/Chicago America/Indiana/Tell_City America/Indiana/Knox America/Menominee America/North_Dakota/Center America/North_Dakota/New_Salem America/North_Dakota/Beulah America/Denver America/Boise America/Phoenix America/Los_Angeles America/Anchorage America/Juneau America/Sitka America/Metlakatla America/Yakutat America/Nome America/Adak Pacific/Honolulu"],
  ["GB", "Europe/London"],
  ["BO", "America/La_Paz"],
  ["BR", "America/Sao_Paulo America/Noronha America/Belem America/Fortaleza America/Recife America/Araguaina America/Maceio America/Bahia America/Campo_Grande America/Cuiaba America/Santarem America/Porto_Velho America/Boa_Vista America/Manaus America/Eirunepe America/Rio_Branco"],
  ["EC", "America/Guayaquil Pacific/Galapagos"],
  ["GY", "America/Guyana"], ["PY", "America/Asuncion"], ["PE", "America/Lima"],
  ["SR", "America/Paramaribo"], ["UY", "America/Montevideo"],
  ["GF", "America/Cayenne"], ["FK", "Atlantic/Stanley"],
  ["PR", "America/Puerto_Rico"], ["VI", "America/St_Thomas"],
  ["GU", "Pacific/Guam"], ["MP", "Pacific/Saipan"], ["AS", "Pacific/Pago_Pago"],
  ["UM", "Pacific/Midway Pacific/Wake Pacific/Johnston"],
];

const representativeZones: Record<string, string[]> = {
  MX: ["America/Mexico_City", "America/Cancun", "America/Hermosillo", "America/Matamoros", "America/Ciudad_Juarez", "America/Tijuana"],
  AR: ["America/Argentina/Buenos_Aires"],
  ES: ["Europe/Madrid", "Atlantic/Canary"],
  PT: ["Europe/Lisbon", "Atlantic/Azores"],
  CL: ["America/Santiago", "America/Punta_Arenas", "Pacific/Easter"],
  US: ["America/New_York", "America/Chicago", "America/Denver", "America/Phoenix", "America/Los_Angeles", "America/Anchorage", "America/Adak", "Pacific/Honolulu"],
  BR: ["America/Sao_Paulo", "America/Manaus", "America/Rio_Branco", "America/Noronha"],
  UM: ["Pacific/Midway", "Pacific/Wake", "Pacific/Johnston"],
};

const cityNames: Record<string, string> = {
  "Europe/Lisbon": "Lisboa",
  "Europe/London": "Londres",
  "America/New_York": "Miami",
  "America/Los_Angeles": "Los Ángeles",
  "America/Mexico_City": "Ciudad de México",
  "America/Bogota": "Bogotá",
  "America/Cancun": "Cancún",
  "America/Ciudad_Juarez": "Ciudad Juárez",
  "America/Sao_Paulo": "São Paulo",
  "America/Noronha": "Fernando de Noronha",
  "Atlantic/Canary": "Islas Canarias",
  "Atlantic/Azores": "Azores",
  "Pacific/Easter": "Isla de Pascua",
  "Pacific/Galapagos": "Galápagos",
  "America/Asuncion": "Asunción",
  "America/Guyana": "Georgetown",
  "Pacific/Johnston": "Atolón Johnston",
  "Pacific/Wake": "Isla Wake",
};

export const zoneGroups = groups.map(([country, values]) => ({
  country,
  zones: representativeZones[country] ?? values.split(" "),
}));

const englishCityNames: Record<string, string> = {
  "Europe/Lisbon": "Lisbon",
  "Europe/London": "London",
  "America/Los_Angeles": "Los Angeles",
  "America/Mexico_City": "Mexico City",
  "Atlantic/Canary": "Canary Islands",
  "Pacific/Easter": "Easter Island",
  "Pacific/Johnston": "Johnston Atoll",
  "Pacific/Wake": "Wake Island",
};

const portugueseCityNames: Record<string, string> = {
  "Atlantic/Azores": "Açores",
  "Pacific/Easter": "Ilha de Páscoa",
  "Pacific/Johnston": "Atol Johnston",
  "Pacific/Wake": "Ilha Wake",
};

export function zoneCity(zone: string, locale: string) {
  const localized = locale.startsWith("en") ? englishCityNames[zone]
    : locale.startsWith("pt") ? portugueseCityNames[zone] : undefined;
  return localized ?? cityNames[zone] ?? zone.split("/").at(-1)?.replaceAll("_", " ") ?? zone;
}

// Match legacy selections by their recent and upcoming UTC offset pattern.
// Comparing across seasons keeps cities with different daylight-saving rules distinct.
export function representativeZone(zone: string) {
  const group = groups.find(([, values]) => values.split(" ").includes(zone));
  if (!group || !supportsZone(zone)) return zone;
  const options = representativeZones[group[0]];
  if (!options || options.includes(zone)) return zone;
  const signature = (timeZone: string) => {
    const formatter = new Intl.DateTimeFormat("en", { timeZone, timeZoneName: "shortOffset" });
    return Array.from({ length: 24 }, (_, month) => formatter
      .formatToParts(Date.UTC(2026, month, 15))
      .find(({ type }) => type === "timeZoneName")?.value).join("|");
  };
  const original = signature(zone);
  return options.find((option) => supportsZone(option) && signature(option) === original) ?? zone;
}
export const defaultZone = "America/Caracas";

export function supportsZone(timeZone: string) {
  try {
    new Intl.DateTimeFormat("en", { timeZone });
    return true;
  } catch {
    return false;
  }
}
