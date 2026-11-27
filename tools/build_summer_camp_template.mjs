import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = "outputs/summer_camp_template";
await fs.mkdir(outputDir, { recursive: true });

const workbook = Workbook.create();
const roster = workbook.worksheets.add("Summer Camp Students");
const instructions = workbook.worksheets.add("Instructions");
const lists = workbook.worksheets.add("Lists");

for (const sheet of [roster, instructions, lists]) {
  sheet.showGridLines = false;
}

const headers = [
  "parent_username",
  "parent_first_name",
  "parent_last_name",
  "parent_phone",
  "parent_email",
  "student_first_name",
  "student_last_name",
  "student_preferred_name",
  "age",
  "gender",
  "camp_week_code",
  "camp_week_name",
  "start_date",
  "end_date",
  "default_room",
];

const examples = [
  [
    "parent_001",
    "Alex",
    "Chen",
    "4165550101",
    "alex.chen@example.com",
    "Emma",
    "Chen",
    "Emma",
    8,
    "Female",
    "SC2026-W1",
    "2026 Summer Camp Week 1",
    new Date("2026-07-06T00:00:00"),
    new Date("2026-07-10T00:00:00"),
    "Room1",
  ],
  [
    "parent_002",
    "Jordan",
    "Wang",
    "4165550102",
    "jordan.wang@example.com",
    "Liam",
    "Wang",
    "Liam",
    9,
    "Male",
    "SC2026-W1",
    "2026 Summer Camp Week 1",
    new Date("2026-07-06T00:00:00"),
    new Date("2026-07-10T00:00:00"),
    "Room2",
  ],
];

const blankRows = Array.from({ length: 40 }, () => headers.map(() => ""));
roster.getRangeByIndexes(0, 0, 1, headers.length).values = [headers];
roster.getRangeByIndexes(1, 0, examples.length, headers.length).values = examples;
roster.getRangeByIndexes(1 + examples.length, 0, blankRows.length, headers.length).values = blankRows;

roster.getRange("A1:O1").format = {
  fill: "#1F4E79",
  font: { bold: true, color: "#FFFFFF" },
  wrapText: true,
};
roster.getRange("A1:O43").format.borders = {
  preset: "inside",
  style: "thin",
  color: "#D9E2F3",
};
roster.getRange("A1:O43").format.borders = {
  preset: "outside",
  style: "medium",
  color: "#9EADCC",
};
roster.getRange("I2:I43").format.numberFormat = "0";
roster.getRange("M2:N43").format.numberFormat = "yyyy-mm-dd";
roster.getRange("A:O").format.autofitColumns();
roster.getRange("A1:O1").format.rowHeight = 36;
roster.freezePanes.freezeRows(1);

roster.getRange("J2:J43").dataValidation = {
  rule: { type: "list", values: ["Female", "Male", "Other", "Prefer not to say"] },
};

instructions.getRange("A1:H1").merge();
instructions.getRange("A1").values = [["Summer Camp Student Import Template"]];
instructions.getRange("A1").format = {
  fill: "#1F4E79",
  font: { bold: true, color: "#FFFFFF", size: 16 },
};

instructions.getRange("A3:B9").values = [
  ["Purpose", "Use this workbook to collect summer camp student information before importing students into the CSAA sign-in / sign-out module."],
  ["Required fields", "parent_username, student_first_name, student_last_name, camp_week_code, camp_week_name, start_date, end_date, default_room."],
  ["Dates", "Use yyyy-mm-dd format. Each camp week should have one start date and one end date."],
  ["Rooms", "Use names such as Room1, Room2, Room3. These names should match the rooms used in the system."],
  ["Scope", "For first launch, only collect basic student, parent, camp week, date, and default room information."],
  ["Later expansion", "Medical notes, authorized pickup names, payment status, and other details can be added later when the school is ready."],
  ["Import note", "The first two rows on the student sheet are examples. Delete or replace them before final import."],
];

instructions.getRange("A13:H13").merge();
instructions.getRange("A14:H14").merge();
instructions.getRange("A13:H13").values = [["Sign-in / Sign-out Policy"]];
instructions.getRange("A14:H14").values = [[
  "Camp day ends at 4:00 PM. Families should sign out and pick up students on time. If a student is signed out after 4:30 PM, a late pickup charge may apply. The exact fee amount should be confirmed by the school before publishing this form to families.",
]];
instructions.getRange("A13:H13").format = {
  fill: "#F59E0B",
  font: { bold: true, color: "#111827" },
};
instructions.getRange("A14:H14").format = {
  fill: "#FFF7ED",
  font: { color: "#7C2D12" },
  wrapText: true,
};

instructions.getRange("A19:B25").values = [
  ["Suggested late pickup wording", "Program ends at 4:00 PM. Pickup after 4:30 PM may result in a late pickup fee."],
  ["Suggested parent-facing wording", "Please arrive before 4:00 PM for pickup. A late pickup charge may apply after 4:30 PM."],
  ["Need school confirmation", "Late pickup fee amount, grace period, and repeated late pickup policy."],
  ["System behavior", "Late pickup is checked after sign-out. If sign-out time is after 4:30 PM, the admin export marks it as late pickup."],
  ["Waiver", "Parent/guardian waiver signature is collected during iPad sign-in and can be exported from the admin Sign-in / Sign-out page."],
  ["Data privacy", "Only collect information needed for camp operation, safety, attendance, and authorized pickup."],
  ["Version", "Template version: 2026-summer-v1"],
];

instructions.getRange("A3:B25").format.borders = {
  preset: "inside",
  style: "thin",
  color: "#E5E7EB",
};
instructions.getRange("A3:B25").format.borders = {
  preset: "outside",
  style: "medium",
  color: "#CBD5E1",
};
instructions.getRange("A3:A25").format = {
  fill: "#EAF2FF",
  font: { bold: true, color: "#17365D" },
};
instructions.getRange("B3:B25").format = {
  wrapText: true,
};
instructions.getRange("A:A").format.columnWidth = 26;
instructions.getRange("B:B").format.columnWidth = 100;
instructions.getRange("A1:H1").format.rowHeight = 30;
instructions.getRange("A14:H14").format.rowHeight = 58;

lists.getRange("A1:D1").values = [["Gender", "Status", "Payment Status", "Example Rooms"]];
lists.getRange("A2:A5").values = [["Female"], ["Male"], ["Other"], ["Prefer not to say"]];
lists.getRange("B2:B4").values = [["active"], ["canceled"], ["waitlist"]];
lists.getRange("C2:C5").values = [["unpaid"], ["deposit"], ["paid"], ["waived"]];
lists.getRange("D2:D9").values = [["Room1"], ["Room2"], ["Room3"], ["Room4"], ["Room5"], ["Room6"], ["Room7"], ["Room8"]];
lists.getRange("A1:D1").format = {
  fill: "#1F4E79",
  font: { bold: true, color: "#FFFFFF" },
};
lists.getRange("A1:D9").format.borders = {
  preset: "all",
  style: "thin",
  color: "#D9E2F3",
};
lists.getRange("A:D").format.autofitColumns();

const inspect = await workbook.inspect({
  kind: "table",
  sheetId: "Summer Camp Students",
  range: "A1:O5",
  include: "values,formulas",
  tableMaxRows: 5,
  tableMaxCols: 15,
});
console.log(inspect.ndjson);

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 50 },
});
console.log(errors.ndjson);

for (const sheetName of ["Summer Camp Students", "Instructions", "Lists"]) {
  const preview = await workbook.render({
    sheetName,
    autoCrop: "all",
    scale: 1,
    format: "png",
  });
  await fs.writeFile(`${outputDir}/${sheetName.replaceAll(" ", "_")}.png`, new Uint8Array(await preview.arrayBuffer()));
}

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(`${outputDir}/CSAA_Summer_Camp_Student_Template.xlsx`);
