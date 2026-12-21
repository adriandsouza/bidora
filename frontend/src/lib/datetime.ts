const formatter = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

export function istInput(value: string): string {
  const parts = Object.fromEntries(
    formatter
      .formatToParts(new Date(value))
      .map(({ type, value }) => [type, value]),
  );
  return `${parts.day}-${parts.month}-${parts.year} ${parts.hour}:${parts.minute}`;
}

export function date(value: string): string {
  return istInput(value).replace(" ", ", ") + " IST";
}

export function istToUtc(value: string): string {
  const match = /^(\d{2})-(\d{2})-(\d{4}) (\d{2}):(\d{2})$/.exec(value);
  if (match) {
    const [, day, month, year, hour, minute] = match;
    const parsed = new Date(
      `${year}-${month}-${day}T${hour}:${minute}:00+05:30`,
    );
    // Round-trip validation rejects impossible dates and times, including 31 February.
    if (
      !Number.isNaN(parsed.getTime()) &&
      istInput(parsed.toISOString()) === value
    )
      return parsed.toISOString();
  }
  throw new Error(
    "Enter a valid IST date and time as dd-mm-yyyy HH:mm (24-hour).",
  );
}
