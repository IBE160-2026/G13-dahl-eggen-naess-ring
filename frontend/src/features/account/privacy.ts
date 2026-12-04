// The player information (NFR-3, #125): the one source for both the short version on
// /ny-bruker («Dette lagrer vi») and the full page /personvern. Built from the PRD's NFR-3
// list, items 1-9 in order. Item 5 promises the 12-month deletion of inactive accounts, which
// Story 1.7's daily job carries out (NFR-3).
// The group writes the final wording; change it here and both places follow.

export type PrivacyItem = {
  /** Heading on /personvern. */
  title: string;
  /** One sentence: the info box shows these, and /personvern starts each item with it. */
  short: string;
  /** More detail, on /personvern only. */
  more?: string;
};

export const PRIVACY_ITEMS: readonly PrivacyItem[] = [
  {
    title: "Hvem spillet er for",
    short: "LifeMode er for deg mellom 15 og 20 år.",
    more: "I testperioden kan bare inviterte testere mellom 18 og 20 år lage bruker.",
  },
  {
    title: "Hvem du kan kontakte",
    short: "Spørsmål om dataene dine sender du til teamet bak LifeMode.",
    more: "LifeMode er et studentprosjekt i IBE160 ved Høgskolen i Molde, laget av gruppe G13. I testperioden er det en i teamet som har ansvaret for testdataene.",
  },
  {
    title: "Hva vi lagrer",
    short:
      "Vi lagrer e-posten, passordet (som en kode ingen kan lese), kallenavnet og spillet ditt.",
    more: "Ingen andre ser kallenavnet. Nettverksadressen din brukes en kort stund for å stoppe for mange forsøk på å lage bruker eller logge inn. I testperioden lagrer vi også testdata fra spillet og koblingen mellom e-posten og testerkoden din.",
  },
  {
    title: "Hva vi bruker det til",
    short: "E-posten brukes bare til innlogging og nytt passord, og resten til å lagre spillet.",
    more: "I testperioden bruker vi også testdataene, med testerkoden din og ikke e-posten, for å se hvordan spillet virker.",
  },
  {
    title: "Hvor lenge vi lagrer det",
    short: "Vi lagrer det til du sletter brukeren, eller til du ikke har spilt på 12 måneder.",
    more: "I testperioden sletter vi alt når analysen er ferdig, senest ved innleveringen i desember.",
  },
  {
    title: "Slik sletter du det",
    short: "«Slett bruker» i menyen sletter brukeren og spillet med en gang.",
    more: "Det kan ikke angres. I testperioden står e-posten og testerkoden din på testerlista til analysen er ferdig.",
  },
  {
    title: "Hvem som behandler dataene",
    short: "Vercel, Railway og Supabase driver spillet for oss.",
    more: "Vercel kjører nettsiden og sender videre til serveren, Railway kjører serveren i EU, og Supabase har databasen i EU. Railway lagrer sine logger, med IP-adresser, i USA i 90 dager, og Vercel lagrer sine logger i 1 time. I testperioden sender vi ingen e-post.",
  },
  {
    title: "Hva vi ikke gjør",
    short: "Ingen reklame, sporing, analyseverktøy eller KI, og vi deler ingenting med andre.",
    more: "Vi bruker heller ikke dataene til markedsføring.",
  },
  {
    title: "Forbli innlogget",
    short: "Noen nettlesere holder deg innlogget etter en omstart, selv uten «Forbli innlogget».",
  },
];
