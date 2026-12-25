"use strict";
// Run with node --test. Use the same fixed-step logic as window.__sim.runFor.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");
const html = readFileSync(join(__dirname, "../demos/hospital/index.html"), "utf8");
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
new vm.Script(script); // Parse the whole script before isolating the non-DOM code.
const end = script.indexOf("/* ===================== rendering");
assert.ok(end > 0, "Cannot locate the boundary between simulation and rendering");

function scenario(id) {
  const ctx = {};
  vm.runInNewContext(script.slice(0, end) + `
    globalThis.api = { newSim, command, stepAll, DT, state: () => sim };
  })();`, ctx);
  const { newSim, command, stepAll, DT, state } = ctx.api;
  newSim(id, 7);
  function advance(seconds) {
    for (let i = 0; i < seconds / DT; ++i) stepAll();
  }
  return { sim: state(), command, advance };
}

test("a STAT pickup releases the interrupted handoff before reassignment", () => {
  const { sim, command, advance } = scenario("stat-lab");
  const first = command("Bring a routine blood sample from room 204 to Lab");
  advance(147);
  const nurse = sim.people.find(p => p.name === "RN-A2");
  assert.equal(nurse.handoff.task.id, first.task.id);
  const robot = nurse.handoff;
  const next = command("Bring a STAT blood sample from room 204 to Lab");
  advance(0.25);
  assert.equal(robot.task.id, next.task.id);
  assert.equal(nurse.hold, false);
  assert.equal(nurse.handoff, null);
  advance(0.25);
  assert.equal(nurse.handoff, robot);
});

test("emergency wording takes priority over delivery requests", () => {
  const { sim, command } = scenario("med-pass");
  const before = sim.tasks.length;
  for (const request of [
    "Patient collapsed in room 204, bring insulin",
    "There is a fire in room 207, bring blankets",
    "Fire in room 999, bring blankets"
  ]) {
    const result = command(request);
    assert.equal(result.ok, false);
    assert.match(result.error, /Emergencies go to staff/);
    assert.equal(sim.tasks.length, before);
  }
  assert.ok(command("Bring blankets to the emergency department").ok);
});

test("all eight morning batch stops contribute walking time", () => {
  const { sim, advance } = scenario("med-pass");
  advance(1800);
  const batches = sim.tasks.filter(t => t.dests?.length > 1);
  assert.equal(batches.length, 2);
  const drops = sim.deliveries.filter(d => batches.some(t => t.id === d.task));
  assert.equal(drops.length, 8);
  for (const drop of drops) assert.ok(drop.nurseS > 0, drop.to);
});

test("a recall lets a collected kitchen order finish", () => {
  const { sim, command, advance } = scenario("med-pass");
  const order = command("Bring 4 nutrition shakes to Ward A");
  const task = sim.tasks.find(t => t.id === order.task.id);
  assert.equal(task.loaded, false);
  advance(257);
  assert.equal(task.loaded, true);
  assert.ok(command("Recall all robots to the dock").ok);
  assert.equal(task.status, "active");
  advance(600);
  assert.equal(task.status, "done");
});

test("a dirty room is cleaned by staff before the UV-C cycle", () => {
  const { sim, advance } = scenario("med-pass");
  const states = [];
  for (let i = 0; i < 4 * 1200; i++) {
    const state = sim.roomState[212];
    if (state !== states.at(-1)) states.push(state);
    if (state === "ready") break;
    advance(0.25);
  }
  assert.deepEqual(states, ["dirty", "cleaning", "cleaned", "uv", "ready"]);
});

test("scripted turnover still waits for linen and pauses UV-C at the door", () => {
  const { sim, advance } = scenario("room-turnover");
  advance(20);
  assert.equal(sim.roomState[207], "linen");
  advance(880);
  assert.equal(sim.roomState[207], "ready");
  assert.ok(sim.uvPauses > 0);
});

test("a named recall returns existing user work to the other robots", () => {
  const { sim, command, advance } = scenario("med-pass");
  const robot = sim.robots.find(r => r.id === "HUM-1");
  const order = command("Bring a blanket to room 204");
  advance(1);
  const original = robot.task;
  assert.equal(original.id, order.task.id);
  assert.ok(command("Recall HUM-1 to the dock").ok);
  advance(0.25);
  assert.equal(robot.mode, "dock");
  assert.equal(robot.task, null);
  assert.equal(original.robot, "SUP-1");
  advance(60);
  assert.equal(robot.task, null);
});

test("user work created after a named recall is eligible even on the same tick", () => {
  const { sim, command, advance } = scenario("med-pass");
  const robot = sim.robots.find(r => r.id === "HUM-1");
  const old = command("Bring a blanket to room 204");
  assert.ok(command("Recall HUM-1 to the dock").ok);
  const fresh = command("Bring a blanket to room 205");
  advance(0.25);
  assert.notEqual(sim.tasks.find(t => t.id === old.task.id).robot, robot.id);
  assert.equal(robot.task.id, fresh.task.id);
});
