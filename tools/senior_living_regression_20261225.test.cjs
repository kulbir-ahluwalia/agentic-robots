"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");

const html = readFileSync(join(__dirname, "../demos/senior-living/index.html"), "utf8");
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
new vm.Script(script);
const end = script.search(/\/\* -+ rendering/);
assert.ok(end > 0, "Missing rendering boundary");

function scenario(id) {
  const ctx = {};
  vm.runInNewContext(script.slice(0, end) + `
    globalThis.api = { newWorld, command, stepSim, DT, state: () => S };
  })();`, ctx);
  const { newWorld, command, stepSim, DT, state } = ctx.api;
  newWorld(id, 7);
  function advance(seconds) {
    for (let i = 0; i < seconds / DT; i++) stepSim();
  }
  return { sim: state(), command, advance };
}

test("escorts reject another resident's room before creating a task", () => {
  const { sim, command } = scenario("ar-family-visit");
  const before = sim.tasks.length;
  for (const request of ["Escort Rosa A. to room 7", "Escort Rosa A. to room 7 at 5 pm"]) {
    assert.equal(command(request).ok, false);
    assert.equal(sim.tasks.length, before);
  }
  assert.equal(command("Escort Rosa A. to room 3").task.to, "Room 3");
  assert.equal(scenario("ar-family-visit").command("Escort Rosa A. to the lounge").ok, true);
});

test("a reported fall remembers staff attendance before the companion arrives", () => {
  const { sim, command, advance } = scenario("morning-routine");
  const report = command("Help, Edith M. fell");
  const task = sim.tasks.find(t => t.id === report.task.id);
  advance(30);
  assert.ok(sim.people.some(p => p.job?.label === "reported fall" && p.job.phase === "stay"));
  assert.equal(task.status, "active");
  advance(270);
  assert.equal(task.status, "done");
  assert.ok(sim.robots.every(r => r.task !== task));
});

test("a missed response is escalated instead of claiming a handoff", () => {
  const { sim, command, advance } = scenario("morning-routine");
  const report = command("Help, Edith M. fell");
  const task = sim.tasks.find(t => t.id === report.task.id);
  advance(1);
  for (const person of sim.people) {
    if (person.job?.label === "reported fall") person.job = null;
  }
  advance(600);
  assert.equal(task.status, "failed");
  assert.match(task.note, /staff attendance/);
  assert.ok(sim.robots.every(r => r.task !== task));
});

test("a second escort cannot replace the first resident destination", () => {
  const { sim, command, advance } = scenario("ar-family-visit");
  const first = command("Escort Rosa A. to the garden");
  const task = sim.tasks.find(t => t.id === first.task.id);
  assert.equal(command("Escort Rosa A. to dining").ok, false);
  advance(10);
  assert.equal(command("Escort Rosa A. to dining").ok, false);
  assert.equal(sim.tasks.filter(t => t.intent === "escort" && t.person === task.person).length, 1);
  advance(290);
  assert.equal(task.status, "done");
  assert.equal(command("Escort Rosa A. to dining").ok, true);
});

test("an escort timeout cannot credit staff time for an unreached destination", () => {
  const { sim, command, advance } = scenario("ar-family-visit");
  const first = command("Escort Rosa A. to the garden");
  const task = sim.tasks.find(t => t.id === first.task.id);
  advance(10);
  const step = task.steps.find(s => s.t === "escort");
  assert.ok(step._started);
  const before = sim.kpi.staffMin;
  step._t0 = sim.t - 541;
  advance(0.5);
  assert.equal(task.status, "failed");
  assert.equal(sim.kpi.staffMin, before);
  assert.equal(sim.people.find(p => p.id === task.person).ov?.tag === task.id, false);
});
