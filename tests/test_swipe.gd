extends SceneTree

const Player := preload("res://player.gd")
const SWIPE_LENGTH: float = 160.0
const SHORT_SWIPE_LENGTH: float = 12.0
const SWIPE_ORIGIN: Vector2 = Vector2(200.0, 400.0)
const STEP_TICKS: int = 6
const JUMP_TICKS: int = 60
const SETTLE_TICKS: int = 40
const SINK_TOLERANCE: float = 0.05

var ticks: int = 0
var failed: bool = false
var steps: Array[Dictionary] = []
var first_scene_id: int = 0


func _initialize() -> void:
	Input.use_accumulated_input = false
	change_scene_to_file("res://main.tscn")
	physics_frame.connect(_on_physics_frame)
	var tick: int = 30
	steps = [
		{"at": tick, "run": _expect_lane.bind(1, "start"), "then": _swipe.bind(Vector2.LEFT, SWIPE_LENGTH)},
		{"at": tick + STEP_TICKS, "run": _expect_lane.bind(0, "swipe left"), "then": _swipe.bind(Vector2.RIGHT, SWIPE_LENGTH)},
		{"at": tick + STEP_TICKS * 2, "run": _expect_lane.bind(1, "swipe right"), "then": _swipe.bind(Vector2.RIGHT, SWIPE_LENGTH)},
		{"at": tick + STEP_TICKS * 3, "run": _expect_lane.bind(2, "second swipe right"), "then": _swipe.bind(Vector2.RIGHT, SWIPE_LENGTH)},
		{"at": tick + STEP_TICKS * 4, "run": _expect_lane.bind(2, "swipe past the last lane"), "then": _swipe.bind(Vector2.LEFT, SHORT_SWIPE_LENGTH)},
		{"at": tick + STEP_TICKS * 5, "run": _expect_lane.bind(2, "swipe shorter than the threshold"), "then": _swipe_chain.bind([Vector2.LEFT, Vector2.UP])},
		{"at": tick + STEP_TICKS * 6, "run": _expect_chained, "then": Callable()},
		{"at": tick + STEP_TICKS * 6 + JUMP_TICKS, "run": _expect_state.bind(Player.State.RUNNING, "landing"), "then": _swipe.bind(Vector2.DOWN, SWIPE_LENGTH)},
		{"at": tick + STEP_TICKS * 7 + JUMP_TICKS, "run": _expect_state.bind(Player.State.SLIDING, "swipe down"), "then": _swipe.bind(Vector2.UP, SWIPE_LENGTH)},
		{"at": tick + STEP_TICKS * 8 + JUMP_TICKS, "run": _expect_state.bind(Player.State.JUMPING, "swipe up out of a slide"), "then": _swipe.bind(Vector2.DOWN, SWIPE_LENGTH)},
		{"at": tick + STEP_TICKS * 11 + JUMP_TICKS, "run": _expect_state.bind(Player.State.SLIDING, "swipe down in the air"), "then": _end_run},
		{"at": tick + STEP_TICKS * 12 + JUMP_TICKS, "run": _expect_game_over, "then": _click_restart},
		{"at": tick + STEP_TICKS * 14 + JUMP_TICKS + SETTLE_TICKS, "run": _expect_restarted, "then": Callable()},
	]


func _player() -> CharacterBody3D:
	return current_scene.get_node("Player")


func _check(condition: bool, message: String) -> void:
	if condition or failed:
		return
	failed = true
	printerr("FAIL: " + message)
	print("FAIL: " + message)
	quit(1)


func _swipe(direction: Vector2, length: float) -> void:
	var to_window: Transform2D = root.get_final_transform()
	var travel: Vector2 = to_window.basis_xform(direction * length)
	var press := InputEventScreenTouch.new()
	press.pressed = true
	press.position = to_window * SWIPE_ORIGIN
	Input.parse_input_event(press)
	var drag := InputEventScreenDrag.new()
	drag.position = press.position + travel
	drag.relative = travel
	Input.parse_input_event(drag)
	var release := InputEventScreenTouch.new()
	release.pressed = false
	release.position = drag.position
	Input.parse_input_event(release)


func _swipe_chain(directions: Array) -> void:
	var to_window: Transform2D = root.get_final_transform()
	var press := InputEventScreenTouch.new()
	press.pressed = true
	press.position = to_window * SWIPE_ORIGIN
	Input.parse_input_event(press)
	var spot: Vector2 = press.position
	for direction: Vector2 in directions:
		var drag := InputEventScreenDrag.new()
		drag.relative = to_window.basis_xform(direction * SWIPE_LENGTH)
		spot += drag.relative
		drag.position = spot
		Input.parse_input_event(drag)
	var release := InputEventScreenTouch.new()
	release.pressed = false
	release.position = spot
	Input.parse_input_event(release)


func _expect_chained() -> void:
	_expect_lane(1, "a left then up swipe without lifting")
	_expect_state(Player.State.JUMPING, "a left then up swipe without lifting")


func _expect_lane(lane: int, after: String) -> void:
	_check(_player().current_lane == lane,
		"after %s: expected lane %d, got %d" % [after, lane, _player().current_lane])


func _expect_state(state: Player.State, after: String) -> void:
	_check(_player().state == state,
		"after %s: expected state %d, got %d" % [after, state, _player().state])


func _end_run() -> void:
	first_scene_id = current_scene.get_instance_id()
	current_scene.on_obstacle_hit()


func _expect_game_over() -> void:
	_check(current_scene.get_node("HUD/GameOverPanel").visible, "game over panel did not show")
	_expect_standing_on_road("after a failed slide")


func _click_restart() -> void:
	var button: Button = current_scene.get_node("HUD/GameOverPanel/VBoxContainer/RestartButton")
	var spot: Vector2 = root.get_final_transform() * button.get_global_rect().get_center()
	for is_pressed: bool in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = is_pressed
		click.position = spot
		click.global_position = spot
		Input.parse_input_event(click)


func _expect_restarted() -> void:
	_check(current_scene.get_instance_id() != first_scene_id, "restart tap did not reload the run")
	_check(current_scene.is_playing, "run is not playing after restart")
	_expect_standing_on_road("after restart")


func _expect_standing_on_road(moment: String) -> void:
	var shape := _player().col_shape.shape as CapsuleShape3D
	_check(is_equal_approx(shape.height, Player.NORMAL_HEIGHT),
		"%s: collider is %.2f tall, expected %.2f" % [moment, shape.height, Player.NORMAL_HEIGHT])
	_check(_player().position.y > -SINK_TOLERANCE,
		"%s: runner sank to y=%.2f" % [moment, _player().position.y])


func _on_physics_frame() -> void:
	if failed or steps.is_empty():
		return
	ticks += 1
	if ticks < steps[0]["at"]:
		return
	var step: Dictionary = steps.pop_front()
	step["run"].call()
	if step["then"].is_valid():
		step["then"].call()
	if steps.is_empty() and not failed:
		print("swipe + restart OK")
		quit(0)
