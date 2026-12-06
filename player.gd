extends CharacterBody3D

enum State { RUNNING, SLIDING, JUMPING, DOWN }

const LANE_POSITIONS: Array[float] = [-2.0, 0.0, 2.0]
const SWIPE_MIN_DISTANCE: float = 48.0
const LANE_SWITCH_SPEED: float = 16.0
const JUMP_FORCE: float = 8.0
const GRAVITY: float = 20.0
const SLIDE_DURATION: float = 0.9
const NORMAL_HEIGHT: float = 1.5     # matches the imported rig's AABB
const SLIDE_HEIGHT: float = 0.75
const LEAN_ANGLE: float = 0.30       # radians of bank while changing lanes
const LEAN_SPEED: float = 10.0
const TURN_ANGLE: float = 0.35
const AIR_TIME: float = 2.0 * JUMP_FORCE / GRAVITY
const DIVE_SPEED: float = 18.0
const JUMP_BUFFER: float = 0.15

const RUN_BASE_SPEED: float = 10.0
const RUN_CADENCE_CURVE: float = 0.5
const BLEND_TIME: float = 0.12
const JUMP_BLEND: float = 0.06
const SLIDE_BLEND: float = 0.08
const RISE_BLEND: float = 0.18
const HIT_BLEND: float = 0.05
const STRETCH: Vector3 = Vector3(0.9, 1.12, 0.9)
const SQUASH: Vector3 = Vector3(1.14, 0.84, 1.14)
const SQUASH_TIME: float = 0.22

var z_speed: float = -10.0      # set by GameManager every frame
var current_lane: int = 1
var state: State = State.RUNNING
var slide_timer: float = 0.0
var swipe_start: Vector2 = Vector2.ZERO
var is_swipe_armed: bool = false
var last_swipe: Vector2i = Vector2i.ZERO
var pending_swipes: Array[Vector2i] = []
var jump_buffer: float = 0.0
var is_slide_queued: bool = false
var squash_tween: Tween

@onready var col_shape: CollisionShape3D = $CollisionShape3D
@onready var model: Node3D = $Model
@onready var anim: AnimationPlayer = $Model/AnimationPlayer

func _ready() -> void:
	position.x = LANE_POSITIONS[current_lane]
	_set_collider(NORMAL_HEIGHT)
	add_to_group("player")
	# build_player.py yaws the rig 180 deg before export so the glb already faces
	# -Z, i.e. away from the chase camera; no extra rotation is needed here.
	_play("Run")

# --- Loop ------------------------------------------------------------------
func _physics_process(delta: float) -> void:
	jump_buffer = maxf(0.0, jump_buffer - delta)
	_apply_gravity(delta)
	_handle_input()
	_tick_slide(delta)
	_smooth_lane()
	_animate(delta)
	velocity.z = z_speed
	move_and_slide()

func _handle_input() -> void:
	if state == State.DOWN:
		return
	if Input.is_action_just_pressed("ui_left"):
		_change_lane(-1)
	if Input.is_action_just_pressed("ui_right"):
		_change_lane(1)
	if Input.is_action_just_pressed("ui_accept"):
		_jump()
	if Input.is_action_just_pressed("ui_down"):
		_slide()
	for swipe in pending_swipes:
		_apply_swipe(swipe)
	pending_swipes.clear()

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		is_swipe_armed = event.pressed
		swipe_start = event.position
		last_swipe = Vector2i.ZERO
	elif event is InputEventScreenDrag and is_swipe_armed:
		var travel: Vector2 = event.position - swipe_start
		if travel.length() < SWIPE_MIN_DISTANCE:
			return
		swipe_start = event.position
		var direction: Vector2i = _swipe_direction(travel)
		if direction != last_swipe:
			last_swipe = direction
			pending_swipes.append(direction)

func _swipe_direction(travel: Vector2) -> Vector2i:
	if absf(travel.x) > absf(travel.y):
		return Vector2i(signi(int(travel.x)), 0)
	return Vector2i(0, signi(int(travel.y)))

func _apply_swipe(direction: Vector2i) -> void:
	if direction.x != 0:
		_change_lane(direction.x)
	elif direction.y < 0:
		_jump()
	else:
		_slide()

func _change_lane(direction: int) -> void:
	current_lane = clampi(current_lane + direction, 0, LANE_POSITIONS.size() - 1)

func _jump() -> void:
	if state == State.JUMPING or not is_on_floor():
		jump_buffer = JUMP_BUFFER
		is_slide_queued = false
		return
	_set_collider(NORMAL_HEIGHT)
	velocity.y = JUMP_FORCE
	state = State.JUMPING
	_play("Jump", JUMP_BLEND)
	anim.seek(0.0)
	_squash(STRETCH)

func _slide() -> void:
	if state != State.JUMPING:
		_start_slide()
		return
	velocity.y = -DIVE_SPEED
	is_slide_queued = true
	jump_buffer = 0.0

func _land() -> void:
	state = State.RUNNING
	_squash(SQUASH)
	if is_slide_queued:
		is_slide_queued = false
		_start_slide()
	elif jump_buffer > 0.0:
		_jump()
	else:
		_play("Run")

func _set_collider(height: float) -> void:
	(col_shape.shape as CapsuleShape3D).height = height
	col_shape.position.y = height / 2.0

func _apply_gravity(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= GRAVITY * delta
	else:
		velocity.y = 0.0
		if state == State.JUMPING:
			_land()

func _tick_slide(delta: float) -> void:
	if state != State.SLIDING:
		return
	slide_timer -= delta
	if slide_timer <= 0.0:
		_end_slide()

func _smooth_lane() -> void:
	var target_x: float = LANE_POSITIONS[current_lane]
	velocity.x = (target_x - position.x) * LANE_SWITCH_SPEED

# --- Animation -------------------------------------------------------------
func _play(clip: String, blend: float = BLEND_TIME) -> void:
	if anim and anim.has_animation(clip):
		anim.play(clip, blend)

func _squash(shape: Vector3) -> void:
	if squash_tween:
		squash_tween.kill()
	model.scale = shape
	squash_tween = create_tween()
	squash_tween.tween_property(model, "scale", Vector3.ONE, SQUASH_TIME) 		.set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

func knock_down() -> void:
	state = State.DOWN
	_set_collider(NORMAL_HEIGHT)
	_play("Hit", HIT_BLEND)

func _animate(delta: float) -> void:
	match state:
		State.RUNNING:
			anim.speed_scale = maxf(0.35, pow(absf(z_speed) / RUN_BASE_SPEED, RUN_CADENCE_CURVE))
		State.JUMPING:
			anim.speed_scale = anim.current_animation_length / AIR_TIME
		_:
			anim.speed_scale = 1.0

	var steer: float = clampf(velocity.x / (LANE_SWITCH_SPEED * 0.5), -1.0, 1.0)
	var follow: float = minf(1.0, LEAN_SPEED * delta)
	model.rotation.z = lerpf(model.rotation.z, -steer * LEAN_ANGLE, follow)
	model.rotation.y = lerpf(model.rotation.y, -steer * TURN_ANGLE, follow)

func _start_slide() -> void:
	state = State.SLIDING
	slide_timer = SLIDE_DURATION
	_set_collider(SLIDE_HEIGHT)
	_play("Slide", SLIDE_BLEND)

func _end_slide() -> void:
	state = State.RUNNING
	_set_collider(NORMAL_HEIGHT)
	_play("Run", RISE_BLEND)
