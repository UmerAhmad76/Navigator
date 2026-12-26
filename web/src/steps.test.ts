import { it, expect } from "vitest";
import { reorder } from "./steps";
it("moves a step without changing the saved template", () => {
  const steps = ["open", "read", "verify"];
  expect(reorder(steps, 2, 1)).toEqual(["open", "verify", "read"]);
  expect(steps[1]).toBe("read");
});
it("keeps boundary steps", () =>
  expect(reorder([1, 2], 0, -1)).toEqual([1, 2]));
import { submissionId } from "./steps";
it("creates distinct submission keys on internal HTTP origins",()=>{
 const id=submissionId()
 expect(id).toMatch(/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/)
 expect(id).not.toEqual(submissionId())
})
