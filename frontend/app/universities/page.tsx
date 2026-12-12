import { redirect } from "next/navigation";

import { UNIVERSITIES } from "@/lib/chrome";

// "/universities" opens where they studied in Pakistan, the list most students come for.
export default function Universities() {
  redirect(UNIVERSITIES);
}
