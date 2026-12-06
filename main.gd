extends Node

const CHUNK_SCENE: PackedScene = preload("res://track_chunk.tscn")

const START_SPEED: float = -10.0
const MAX_SPEED: float = -22.0
const SPEED_INCREMENT: float = 0.05    # units/s² — 240s to reach max speed
const CHUNK_LENGTH: float = 20.0
const CHUNKS_AHEAD: int = 5
const GRACE_CHUNKS: int = 2
const CAM_HEIGHT: float = 2.7
const CAM_DISTANCE: float = 4.6
const CAM_LOOK_HEIGHT: float = 0.7
const CAM_LOOK_AHEAD: float = 7.0
const CAM_LANE_FOLLOW: float = 0.6
const CAM_JUMP_FOLLOW: float = 0.35
const CAM_LERP: float = 8.0
const CAM_FOV_PORTRAIT: float = 68.0
const CAM_FOV_LANDSCAPE: float = 52.0
const CAM_ASPECT_PORTRAIT: float = 0.6
const CAM_ASPECT_LANDSCAPE: float = 1.6
const CAM_FOV_SPEED_BOOST: float = 8.0

var current_speed: float = START_SPEED
var score: float = 0.0
var is_playing: bool = true
var chunks_spawned: int = 0
var next_chunk_z: float = 0.0
var base_fov: float = CAM_FOV_PORTRAIT

@onready var player: CharacterBody3D = $Player
@onready var camera: Camera3D = $Camera3D
@onready var track_spawner: Node3D = $TrackSpawner
@onready var hud: CanvasLayer = $HUD


func _ready() -> void:
	add_to_group("game_manager")
	get_viewport().size_changed.connect(_fit_camera_to_aspect)
	_fit_camera_to_aspect()
	camera.global_position = _camera_target()
	_aim_camera()
	# Pre-fill chunk pool ahead of player
	for _i in range(CHUNKS_AHEAD):
		_spawn_chunk()


func _process(delta: float) -> void:
	if not is_playing:
		return

	# Gradually increase speed (negative = forward in -Z)
	current_speed = max(MAX_SPEED, current_speed - SPEED_INCREMENT * delta)
	player.z_speed = current_speed

	# Score: accumulate distance equivalent
	score += abs(current_speed) * delta
	hud.update_score(int(score))

	var target: Vector3 = _camera_target()
	var eased: Vector3 = camera.global_position.lerp(target, min(1.0, CAM_LERP * delta))
	camera.global_position = Vector3(eased.x, eased.y, target.z)
	_aim_camera()

	var speed_ratio: float = inverse_lerp(START_SPEED, MAX_SPEED, current_speed)
	camera.fov = base_fov + CAM_FOV_SPEED_BOOST * speed_ratio

	# Maintain chunk pool: spawn when fewer than CHUNKS_AHEAD are ahead
	var threshold: float = player.global_position.z - (CHUNK_LENGTH * CHUNKS_AHEAD)
	if next_chunk_z > threshold:
		_spawn_chunk()


func _spawn_chunk() -> void:
	var chunk: StaticBody3D = CHUNK_SCENE.instantiate()
	# y = -0.1 so the top surface (BoxMesh H=0.2, centered) sits at y=0
	chunk.position = Vector3(0.0, -0.1, next_chunk_z)
	next_chunk_z -= CHUNK_LENGTH
	track_spawner.add_child(chunk)
	chunk.setup(player, chunks_spawned < GRACE_CHUNKS)
	chunks_spawned += 1


func _camera_target() -> Vector3:
	var runner: Vector3 = player.global_position
	return Vector3(
		runner.x * CAM_LANE_FOLLOW,
		CAM_HEIGHT + runner.y * CAM_JUMP_FOLLOW,
		runner.z + CAM_DISTANCE
	)


func _aim_camera() -> void:
	camera.look_at(
		Vector3(camera.global_position.x, CAM_LOOK_HEIGHT, player.global_position.z - CAM_LOOK_AHEAD),
		Vector3.UP
	)


func _fit_camera_to_aspect() -> void:
	var view: Vector2 = get_viewport().get_visible_rect().size
	var landscape_weight: float = clampf(
		inverse_lerp(CAM_ASPECT_PORTRAIT, CAM_ASPECT_LANDSCAPE, view.x / view.y), 0.0, 1.0
	)
	base_fov = lerpf(CAM_FOV_PORTRAIT, CAM_FOV_LANDSCAPE, landscape_weight)


func on_obstacle_hit() -> void:
	if not is_playing:
		return
	is_playing = false
	player.z_speed = 0.0
	player.velocity = Vector3.ZERO
	player.knock_down()
	hud.show_game_over(int(score))
