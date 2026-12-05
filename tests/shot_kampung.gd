extends SceneTree

const SETTLE_FRAMES: int = 10
const SHOT_SIZE: Vector2i = Vector2i(900, 700)
const VIEW_DIRECTION: Vector3 = Vector3(-0.55, 0.42, 1.0)
const CAMERA_FOV: float = 40.0

var frames: int = 0
var viewport: SubViewport
var model_name: String = "house_gable"
var out_path: String = "user://kampung.png"


func _initialize() -> void:
	var argv := OS.get_cmdline_user_args()
	if argv.size() > 0:
		model_name = argv[0]
	if argv.size() > 1:
		out_path = argv[1]

	viewport = SubViewport.new()
	viewport.size = SHOT_SIZE
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(viewport)

	var stage := Node3D.new()
	viewport.add_child(stage)

	var main_scene: Node = (load("res://main.tscn") as PackedScene).instantiate()
	var world := WorldEnvironment.new()
	world.environment = main_scene.get_node("WorldEnvironment").environment
	main_scene.free()
	stage.add_child(world)

	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(deg_to_rad(-48.0), deg_to_rad(-35.0), 0.0)
	sun.light_energy = 1.6
	sun.shadow_enabled = true
	stage.add_child(sun)

	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(80.0, 80.0)
	ground.mesh = plane
	var grass := StandardMaterial3D.new()
	grass.albedo_color = Color(0.3, 0.5, 0.24)
	ground.material_override = grass
	stage.add_child(ground)

	var model: Node3D = (load("res://models/kampung/%s.glb" % model_name) as PackedScene).instantiate()
	stage.add_child(model)

	var player: Node3D = (load("res://player.tscn") as PackedScene).instantiate()
	player.set_physics_process(false)
	stage.add_child(player)

	var bounds := Bounds.in_parent(model)
	player.position = Vector3(bounds.end.x + 0.6, 0.0, bounds.end.z + 0.6)
	var centre := bounds.get_center()
	var reach: float = bounds.size.length() * 0.5 / tan(deg_to_rad(CAMERA_FOV * 0.5)) + 1.0
	var camera := Camera3D.new()
	camera.fov = CAMERA_FOV
	stage.add_child(camera)
	camera.look_at_from_position(centre + VIEW_DIRECTION.normalized() * reach, centre)
	camera.make_current()


func _process(_delta: float) -> bool:
	frames += 1
	if frames < SETTLE_FRAMES:
		return false
	var image: Image = viewport.get_texture().get_image()
	image.save_png(out_path)
	print("shot saved: ", out_path)
	return true
