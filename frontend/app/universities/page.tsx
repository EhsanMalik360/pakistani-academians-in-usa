import { redirect } from "next/navigation";

import { UNIVERSITIES } from "@/lib/chrome";

// "/universities" opens where they teach abroad.
export default function Universities() {
  redirect(UNIVERSITIES);
}
