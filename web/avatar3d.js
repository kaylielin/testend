/* 3D rigged avatar: VRM model driven by SignAvatar recordings.
 *
 * Bone rotations come from Kalidokit (MediaPipe → VRM retargeting math):
 * arms/spine from pose landmarks, fingers/wrists from hand landmarks.
 * Face expressions map directly from the recorded ARKit blendshapes.
 * Exposed as window.Avatar3D; the classic viewer script drives it.
 */

import * as THREE from "three";
import { GLTFLoader } from "./vendor/GLTFLoader.js";
import { VRMLoaderPlugin, VRMUtils } from "./vendor/three-vrm.module.js";
import * as Kalidokit from "./vendor/kalidokit.es.js";

let renderer = null;
let scene = null;
let cam = null;
let vrm = null;
let ready = false;

const TARGET = new THREE.Vector3(0, 1.05, 0); // orbit center; refit to the model on load
let baseDist = 2.2;                            // distance that frames the upper body
const BASE_2D_DIST = 1.4;                      // typical 2D-stage dist; wheel zoom maps through this

function init(canvas) {
  renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(window.devicePixelRatio || 1);
  scene = new THREE.Scene();
  cam = new THREE.PerspectiveCamera(30, 1, 0.1, 30);

  scene.add(new THREE.HemisphereLight(0xe8e4d9, 0x30343c, 1.4));
  const key = new THREE.DirectionalLight(0xfff2dd, 1.6);
  key.position.set(1.5, 2.5, 2.0);
  scene.add(key);

  const grid = new THREE.GridHelper(2.4, 16, 0x39404a, 0x232830);
  scene.add(grid);

  return loadModel("models/avatar.vrm");
}

function loadModel(url) {
  ready = false;
  const loader = new GLTFLoader();
  loader.register(parser => new VRMLoaderPlugin(parser));
  return new Promise((resolve, reject) => {
    loader.load(
      url,
      gltf => {
        if (vrm) {
          scene.remove(vrm.scene);
          VRMUtils.deepDispose(vrm.scene);
        }
        vrm = gltf.userData.vrm;
        VRMUtils.removeUnnecessaryVertices(gltf.scene);
        VRMUtils.combineSkeletons(gltf.scene);
        if (VRMUtils.rotateVRM0) VRMUtils.rotateVRM0(vrm); // vrm0 → face +Z
        scene.add(vrm.scene);
        vrm.scene.rotation.y = Math.PI; // face the default camera
        vrm.scene.updateMatrixWorld(true);

        // frame the upper body from the model's own proportions
        const head = new THREE.Vector3();
        const hips = new THREE.Vector3();
        vrm.humanoid.getNormalizedBoneNode("head").getWorldPosition(head);
        vrm.humanoid.getNormalizedBoneNode("hips").getWorldPosition(hips);
        TARGET.set(0, hips.y + (head.y - hips.y) * 0.72, 0);
        baseDist = Math.max(1.6, (head.y - hips.y) * 3.6);

        captureArmRest();
        ready = true;
        resolve();
      },
      undefined,
      reject,
    );
  });
}

/* Axis-convention tuning between our recordings, kalidokit, and the VRM rig.
 * Mutable at runtime (window.Avatar3D.tune) for empirical calibration. */
/* Calibrated against the DGS reference clip (see session notes): kalidokit
 * wants MediaPipe-native (unmirrored) input and its rotations then apply to
 * the normalized VRM rig without sign flips. */
const TUNE = { unmirror: true, fx: 1, fy: 1, fz: 1, swapSides: false, hipsYaw: 0, sceneYaw: 0 };

const poseLm = (pts, vis, world) =>
  pts.map((p, j) => ({
    x: TUNE.unmirror ? (world ? -p[0] : 1 - p[0]) : p[0],
    y: p[1],
    z: p[2],
    visibility: vis ? vis[j] : 1,
  }));

const handLm = pts =>
  pts.map(p => ({ x: TUNE.unmirror ? 1 - p[0] : p[0], y: p[1], z: p[2], visibility: 1 }));

/* ── two-bone IK: anchor avatar wrists to the recorded wrist positions ──
 * Kalidokit's forward rotation chains drift positionally; sign language
 * needs the hands WHERE the signer put them. We solve shoulder+elbow
 * rotations analytically so the avatar wrist lands on the pose-landmark
 * wrist (scaled signer→avatar arm length), elbow steered by the recorded
 * elbow as a pole hint. */
const ARM = {};  // per side: nodes, rest dirs/quats, segment lengths

function captureArmRest() {
  for (const side of ["left", "right"]) {
    const upper = vrm.humanoid.getNormalizedBoneNode(`${side}UpperArm`);
    const lower = vrm.humanoid.getNormalizedBoneNode(`${side}LowerArm`);
    const hand = vrm.humanoid.getNormalizedBoneNode(`${side}Hand`);
    const s = new THREE.Vector3(), e = new THREE.Vector3(), w = new THREE.Vector3();
    upper.getWorldPosition(s);
    lower.getWorldPosition(e);
    hand.getWorldPosition(w);
    ARM[side] = {
      upper, lower, hand,
      L1: s.distanceTo(e),
      L2: e.distanceTo(w),
      restDirUpper: e.clone().sub(s).normalize(),
      restDirLower: w.clone().sub(e).normalize(),
      restQUpper: upper.getWorldQuaternion(new THREE.Quaternion()),
      restQLower: lower.getWorldQuaternion(new THREE.Quaternion()),
    };

    // rest palm basis for exact wrist orientation (from the finger root bones)
    const mid = vrm.humanoid.getNormalizedBoneNode(`${side}MiddleProximal`);
    const idx = vrm.humanoid.getNormalizedBoneNode(`${side}IndexProximal`);
    const lit = vrm.humanoid.getNormalizedBoneNode(`${side}LittleProximal`);
    if (mid && idx && lit) {
      const m = mid.getWorldPosition(new THREE.Vector3());
      const i = idx.getWorldPosition(new THREE.Vector3());
      const l = lit.getWorldPosition(new THREE.Vector3());
      ARM[side].restQHand = hand.getWorldQuaternion(new THREE.Quaternion());
      ARM[side].restPalm = palmBasis(w, m, i, l);
    }
  }

  // avatar body frame: sign locations map body-relative (chin stays chin,
  // chest stays chest) instead of by metric arm-length scaling — anime
  // proportions would otherwise land face-level signs at the collar
  const sL = ARM.left.upper.getWorldPosition(new THREE.Vector3());
  const sR = ARM.right.upper.getWorldPosition(new THREE.Vector3());
  const hips = vrm.humanoid.getNormalizedBoneNode("hips").getWorldPosition(new THREE.Vector3());
  const sMid = sL.clone().add(sR).multiplyScalar(0.5);
  BODY.shoulder = { left: sL, right: sR };
  BODY.width = sL.distanceTo(sR);
  BODY.torso = sMid.distanceTo(hips);
  BODY.right = sR.clone().sub(sL).normalize();
  BODY.up = sMid.clone().sub(hips).normalize();
  BODY.fwd = new THREE.Vector3().crossVectors(BODY.right, BODY.up).normalize();
}

const BODY = {};

/* orthonormal RIGHT-HANDED palm basis: x = wrist→middle, y ⟂ palm plane,
 * z = x×y. (A left-handed basis would break setFromRotationMatrix.) */
function palmBasis(wrist, middle, index, little) {
  const f = middle.clone().sub(wrist).normalize();
  const across = index.clone().sub(little).normalize();
  const n = new THREE.Vector3().crossVectors(f, across).normalize();
  const a = new THREE.Vector3().crossVectors(f, n);
  return new THREE.Matrix4().makeBasis(f, n, a);
}

/* Stored (mirrored) MediaPipe world coords → avatar display space.
 * MediaPipe: x right, y down, z more NEGATIVE toward the camera.
 * Avatar:    x screen-right, y up, z toward the camera. */
const mpToAvatar = p => new THREE.Vector3(-p[0], -p[1], -p[2]);

function aimBoneWorld(bone, restDir, restQ, targetDir, lerp) {
  const parentQ = bone.parent.getWorldQuaternion(new THREE.Quaternion());
  const delta = new THREE.Quaternion().setFromUnitVectors(restDir, targetDir);
  const local = parentQ.invert().multiply(delta.multiply(restQ));
  bone.quaternion.slerp(local, lerp);
  bone.updateWorldMatrix(true, true);  // children too: the elbow reads its new position
}

function solveArm(side, poseWorld, visOK, handPresent, lerp = 0.55) {
  const arm = ARM[side];
  if (!arm) return;
  const [iSho, iElb, iWri] = side === "left" ? [11, 13, 15] : [12, 14, 16];
  // a detected hand vouches for the wrist even when pose visibility dips
  if (!visOK(iSho) || (!visOK(iWri) && !handPresent)) {
    // no reliable target: ease back toward rest
    arm.upper.quaternion.slerp(new THREE.Quaternion(), 0.08);
    arm.lower.quaternion.slerp(new THREE.Quaternion(), 0.08);
    return;
  }
  const sho = mpToAvatar(poseWorld[iSho]);
  const elb = mpToAvatar(poseWorld[iElb]);
  const wri = mpToAvatar(poseWorld[iWri]);

  // signer body frame (in the same mapped space)
  const sgL = mpToAvatar(poseWorld[11]);
  const sgR = mpToAvatar(poseWorld[12]);
  const hgMid = mpToAvatar(poseWorld[23]).add(mpToAvatar(poseWorld[24])).multiplyScalar(0.5);
  const sgMid = sgL.clone().add(sgR).multiplyScalar(0.5);
  const widthS = sgL.distanceTo(sgR);
  const torsoS = sgMid.distanceTo(hgMid);
  if (widthS < 1e-3 || torsoS < 1e-3) return;
  const upS = sgMid.clone().sub(hgMid).normalize();
  let rightS = sgR.clone().sub(sgL);
  rightS.sub(upS.clone().multiplyScalar(rightS.dot(upS))).normalize();
  const fwdS = new THREE.Vector3().crossVectors(rightS, upS).normalize();

  // body-relative offset: normalized by shoulder width / torso length
  const bodyRel = v => {
    const o = v.clone().sub(sho);
    return {
      x: o.dot(rightS) / widthS,
      y: o.dot(upS) / torsoS,
      z: o.dot(fwdS) / torsoS,
    };
  };
  const rebuild = c =>
    BODY.shoulder[side].clone()
      .add(BODY.right.clone().multiplyScalar(c.x * BODY.width))
      .add(BODY.up.clone().multiplyScalar(c.y * BODY.torso))
      .add(BODY.fwd.clone().multiplyScalar(c.z * BODY.torso));

  const S = arm.upper.getWorldPosition(new THREE.Vector3());
  const rel = rebuild(bodyRel(wri)).sub(BODY.shoulder[side]);
  const maxReach = (arm.L1 + arm.L2) * 0.985;
  if (rel.length() > maxReach) rel.setLength(maxReach);
  const T = S.clone().add(rel);

  // elbow position via law of cosines + pole hint from the recorded elbow
  const d = T.clone().sub(S);
  const dl = Math.max(d.length(), 1e-4);
  const dirn = d.clone().divideScalar(dl);
  const a = Math.min(Math.max((arm.L1 ** 2 - arm.L2 ** 2 + dl ** 2) / (2 * dl), -arm.L1), arm.L1);
  const h = Math.sqrt(Math.max(arm.L1 ** 2 - a * a, 0));
  const pole = rebuild(bodyRel(elb)).sub(S);
  let m = pole.clone().sub(dirn.clone().multiplyScalar(pole.dot(dirn)));
  if (m.lengthSq() < 1e-6) m = new THREE.Vector3(0, -1, 0.2);  // degenerate: elbow drops down
  m.normalize();
  const elbowPos = S.clone().add(dirn.clone().multiplyScalar(a)).add(m.multiplyScalar(h));

  aimBoneWorld(arm.upper, arm.restDirUpper, arm.restQUpper,
    elbowPos.clone().sub(S).normalize(), lerp);
  aimBoneWorld(arm.lower, arm.restDirLower, arm.restQLower,
    T.clone().sub(arm.lower.getWorldPosition(new THREE.Vector3())).normalize(), lerp);
}

function rigRotation(name, rot, dampener = 1, lerp = 0.35) {
  const bone = vrm.humanoid.getNormalizedBoneNode(name);
  if (!bone || !rot) return;
  const q = new THREE.Quaternion().setFromEuler(
    new THREE.Euler(
      TUNE.fx * rot.x * dampener,
      TUNE.fy * rot.y * dampener,
      TUNE.fz * rot.z * dampener,
      "XYZ",
    ),
  );
  bone.quaternion.slerp(q, lerp);
}

/* kalidokit hand keys → VRM1 humanoid bone names (thumb bones were renamed) */
const FINGER_BONES = [
  ["ThumbProximal", "ThumbMetacarpal"],
  ["ThumbIntermediate", "ThumbProximal"],
  ["ThumbDistal", "ThumbDistal"],
  ["IndexProximal", "IndexProximal"],
  ["IndexIntermediate", "IndexIntermediate"],
  ["IndexDistal", "IndexDistal"],
  ["MiddleProximal", "MiddleProximal"],
  ["MiddleIntermediate", "MiddleIntermediate"],
  ["MiddleDistal", "MiddleDistal"],
  ["RingProximal", "RingProximal"],
  ["RingIntermediate", "RingIntermediate"],
  ["RingDistal", "RingDistal"],
  ["LittleProximal", "LittleProximal"],
  ["LittleIntermediate", "LittleIntermediate"],
  ["LittleDistal", "LittleDistal"],
];

function rigHand(side, handLms, worldLms) {
  const lower = side.toLowerCase();

  // wrist orientation: exact palm plane from the world landmarks
  const arm = ARM[lower];
  if (arm && arm.restPalm && worldLms) {
    const w = mpToAvatar(worldLms[0]);
    const basis = palmBasis(w, mpToAvatar(worldLms[9]), mpToAvatar(worldLms[5]), mpToAvatar(worldLms[17]));
    const delta = new THREE.Quaternion()
      .setFromRotationMatrix(basis)
      .multiply(new THREE.Quaternion().setFromRotationMatrix(arm.restPalm).invert());
    const parentQ = arm.hand.parent.getWorldQuaternion(new THREE.Quaternion());
    const local = parentQ.invert().multiply(delta.multiply(arm.restQHand.clone()));
    arm.hand.quaternion.slerp(local, 0.5);
  }

  // finger curls from kalidokit
  const rig = Kalidokit.Hand.solve(handLms, side);
  if (!rig) return;
  for (const [kaliName, vrmName] of FINGER_BONES)
    rigRotation(`${lower}${vrmName}`, rig[`${side}${kaliName}`]);
}

/* subtle torso life: chest roll from the shoulder line, yaw from shoulder
 * depth difference — keeps the trunk from looking like a statue */
function rigTorso(poseWorld) {
  const sL = mpToAvatar(poseWorld[11]);
  const sR = mpToAvatar(poseWorld[12]);
  const d = sR.clone().sub(sL);
  const width = d.length() || 1e-3;
  rigRotation("chest", {
    x: 0,
    y: -Math.atan2(d.z, Math.abs(d.x)) * 0.5,  // one shoulder forward → slight turn
    z: Math.atan2(d.y, Math.abs(d.x)) * 0.6,   // shoulder tilt → slight lean
  }, 1, 0.15);
  const chest = vrm.humanoid.getNormalizedBoneNode("chest");
  if (chest) chest.updateWorldMatrix(true, true);  // arms read fresh shoulder positions
}

/* head orientation straight from ear/nose geometry (we store no face
 * landmarks); expects unmirrored (native-convention) landmarks */
function rigHead(poseLms) {
  const nose = poseLms[0], lEar = poseLms[7], rEar = poseLms[8];
  const earMidX = (lEar.x + rEar.x) / 2;
  const earMidY = (lEar.y + rEar.y) / 2;
  const earDist = Math.hypot(lEar.x - rEar.x, lEar.y - rEar.y) || 1e-3;
  rigRotation("head", {
    x: (nose.y - earMidY) / earDist - 0.45,           // pitch: nose sits below the ear line
    y: (nose.x - earMidX) / earDist * 1.4,            // yaw
    z: Math.atan2(lEar.y - rEar.y, lEar.x - rEar.x),  // roll along the ear line
  }, 0.8, 0.3);
}

/* recorded ARKit blendshapes → VRM1 expressions */
function rigFace(bs) {
  const em = vrm.expressionManager;
  if (!em || !bs) return;
  const v = n => bs[n] || 0;
  const set = (name, val) => em.setValue(name, Math.min(1, Math.max(0, val)));
  set("blinkLeft", v("eyeBlinkLeft"));
  set("blinkRight", v("eyeBlinkRight"));
  set("aa", v("jawOpen") * 1.3);
  set("ou", v("mouthPucker") * 0.9);
  set("happy", Math.max(v("mouthSmileLeft"), v("mouthSmileRight")) * 0.7);
  set("surprised", Math.max(0, v("browInnerUp") - 0.3) * 0.8);
}

function update(frame, dt) {
  if (!ready || !frame) return;
  vrm.scene.rotation.y = Math.PI + TUNE.sceneYaw;

  if (frame.pose) {
    const vis = frame.pose.visibility;
    const visOK = i => (vis ? vis[i] : 1) >= 0.4;
    const hasHand = side => (frame.hands || []).some(h => h.handedness.toLowerCase() === side);
    rigTorso(frame.pose.world_landmarks);
    solveArm("left", frame.pose.world_landmarks, visOK, hasHand("left"));
    solveArm("right", frame.pose.world_landmarks, visOK, hasHand("right"));
    rigHead(poseLm(frame.pose.landmarks, frame.pose.visibility, false));
  }
  for (const h of frame.hands || [])
    rigHand(h.handedness, handLm(h.landmarks), h.world_landmarks);
  rigFace(frame.face ? frame.face.blendshapes : null);
  vrm.update(dt || 0.016);
}

function setCamera(c) {
  if (!cam) return;
  // reuse the 2D stage's orbit params; scale its dist into avatar framing
  const dist = baseDist * (c.dist / BASE_2D_DIST);
  cam.position.set(
    TARGET.x + dist * Math.cos(c.pitch) * Math.sin(c.yaw),
    TARGET.y + dist * Math.sin(c.pitch),
    TARGET.z + dist * Math.cos(c.pitch) * Math.cos(c.yaw),
  );
  cam.lookAt(TARGET);
}

function resize(w, h) {
  if (!renderer) return;
  renderer.setSize(w, h, false);
  cam.aspect = w / h;
  cam.updateProjectionMatrix();
}

function render() {
  if (renderer && ready) renderer.render(scene, cam);
}

window.Avatar3D = {
  init,
  loadModel,
  update,
  setCamera,
  resize,
  render,
  tune: TUNE,
  solvers: Kalidokit,  // exposed for calibration in the console
  get ready() { return ready; },
};
