import { area } from "@/i18n/page"

export const aboutYou = area("aboutYou", {
  heading: "About you",
  age: "Age in years",
  sex: "Sex",
  female: "Female",
  male: "Male",
  intersex: "Intersex",
  prefer_not_to_say: "Prefer not to say",
  save: "Save",
  saved: "Saved.",
}, {
  errorWhat: "Your age and sex",
  outdatedTitle: "Please enter your age again",
  entered: "You entered {age}. {status}",
  enteredOn: "You entered {age} on {date}. {status}",
  notRecorded: "Not recorded",
  givenOn: "Age given on {date}.",
  why: "Some published methods and laboratory ranges depend on age and sex. We ask for your age again every 12 months. Your date of birth is not stored.",
})
