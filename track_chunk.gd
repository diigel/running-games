extends StaticBody3D

# Loaded at spawn time — missing paths are skipped gracefully
const OBSTACLE_PATHS: Array[String] = [
	"res://obstacle_jump.tscn",
	"res://obstacle_jump.tscn",    # double weight → ~40% spawn rate
	"res://obstacle_slide.tscn",
	"res://obstacle_slide.tscn",   # double weight → ~40% spawn rate
	"res://obstacle_wide.tscn",
]
const LANE_POSITIONS: Array[float] = [-2.0, 0.0, 2.0]
const ROAD_EDGE: float = 3.45
const ROAD_CLEARANCE: float = 0.15
const CHUNK_LENGTH: float = 20.0
const DELETE_BUFFER: float = 30.0   # units behind player before deletion

# The chunk root sits at y=-0.1 (main.gd) so the floor top lands at y=0.
# Obstacles are authored against world y=0, so lift them back by the same amount.
const FLOOR_TOP_LOCAL: float = 0.1
const VERGE_TOP_LOCAL: float = 0.05

const ROAD_COLOR: Color = Color(0.47, 0.36, 0.25)
const RUT_COLOR: Color = Color(0.36, 0.27, 0.18)
const EDGING_COLOR: Color = Color(0.50, 0.47, 0.42)
const VERGE_COLOR: Color = Color(0.24, 0.45, 0.20)
const GROUND_SHADE: Color = Color(0.72, 0.72, 0.72)
const ROAD_NOISE_FREQUENCY: float = 0.03
const VERGE_NOISE_FREQUENCY: float = 0.015
const GROUND_TEXTURE_SCALE: float = 0.12
const GROUND_TEXTURE_SIZE: int = 256

const LOT_LENGTH: float = 10.0
const LOTS_PER_SIDE: int = 2
const LOT_MARGIN: float = 0.4
const FENCE_LINE: float = 4.2
const FENCE_PIECE_LENGTH: float = 2.0
const GATE_HALF_WIDTH: float = 1.0
const BUILDING_LINE: float = 5.2
const BUILDING_SETBACK_MAX: float = 0.8
const CANOPY_ROWS: int = 3
const CANOPY_ROW_GAP: float = 0.4
const CANOPY_ROW_SPACING: float = 3.2
const CANOPY_SCALE_MIN: float = 0.9
const CANOPY_SCALE_MAX: float = 1.3
const YARD_PLANTS: int = 5
const YARD_PLANT_WIDTH_MIN: float = 0.35
const YARD_PLANT_WIDTH_MAX: float = 0.85
const YARD_INSET: float = 0.4
const FAR_ROW_START: float = 26.0
const FAR_ROW_DEPTH: float = 30.0
const FAR_ROW_COUNT: int = 3
const FAR_ROW_SCALE_MIN: float = 1.3
const FAR_ROW_SCALE_MAX: float = 1.9

const GARDEN: String = "garden"
const BUILDING_GROUP: StringName = &"kampung_building"
const CANOPY_GROUP: StringName = &"kampung_canopy"

const FENCE_BAMBOO: PackedScene = preload("res://models/kampung/fence_bamboo.glb")
const WALL_LOW: PackedScene = preload("res://models/kampung/wall_low.glb")
const BANANA_PLANT: PackedScene = preload("res://models/kampung/banana_plant.glb")
const COCONUT_PALM: PackedScene = preload("res://models/kampung/coconut_palm.glb")

const BUILDING_SCENES: Dictionary[String, PackedScene] = {
	"house_gable": preload("res://models/kampung/house_gable.glb"),
	"house_wood": preload("res://models/kampung/house_wood.glb"),
	"house_hipped": preload("res://models/kampung/house_hipped.glb"),
	"house_joglo": preload("res://models/kampung/house_joglo.glb"),
	"shop": preload("res://models/kampung/shop.glb"),
	"guard_post": preload("res://models/kampung/guard_post.glb"),
	"prayer_hall": preload("res://models/kampung/prayer_hall.glb"),
}
const FENCE_SCENES: Dictionary[String, PackedScene] = {
	"house_gable": FENCE_BAMBOO,
	"house_wood": FENCE_BAMBOO,
	GARDEN: FENCE_BAMBOO,
	"house_hipped": WALL_LOW,
	"house_joglo": WALL_LOW,
}
const LOT_BAG: Array[String] = [
	"house_gable", "house_gable", "house_gable",
	"house_wood", "house_wood",
	"house_hipped", "house_hipped",
	GARDEN, GARDEN,
	"shop", "guard_post", "house_joglo", "prayer_hall",
]

# Art from the Stylized Nature MegaKit (Quaternius) in res://glTF/.
const CANOPY_SCENES: Array[PackedScene] = [
	preload("res://glTF/CommonTree_1.gltf"),
	preload("res://glTF/CommonTree_2.gltf"),
	preload("res://glTF/CommonTree_3.gltf"),
	preload("res://glTF/CommonTree_4.gltf"),
	preload("res://glTF/CommonTree_5.gltf"),
	COCONUT_PALM, COCONUT_PALM, COCONUT_PALM,
	BANANA_PLANT, BANANA_PLANT, BANANA_PLANT,
]
const YARD_SCENES: Array[PackedScene] = [
	preload("res://glTF/Bush_Common.gltf"),
	preload("res://glTF/Bush_Common_Flowers.gltf"),
	preload("res://glTF/Plant_1_Big.gltf"),
	preload("res://glTF/Plant_7_Big.gltf"),
	preload("res://glTF/Grass_Common_Short.gltf"),
	preload("res://glTF/Grass_Common_Tall.gltf"),
	preload("res://glTF/Grass_Wispy_Short.gltf"),
	preload("res://glTF/Grass_Wispy_Tall.gltf"),
	preload("res://glTF/Clover_1.gltf"),
	preload("res://glTF/Flower_3_Group.gltf"),
	preload("res://glTF/Flower_4_Group.gltf"),
]

static var road_material: StandardMaterial3D
static var verge_material: StandardMaterial3D
static var lot_bag: Array[String] = []
static var last_lot: String = ""

var player: CharacterBody3D = null

func setup(player_ref: CharacterBody3D, grace: bool = false) -> void:
	player = player_ref
	_apply_materials()
	_spawn_scenery()
	if not grace:
		_spawn_obstacle()

func _process(_delta: float) -> void:
	# Delete this chunk when it's sufficiently behind the player
	if player and global_position.z > player.global_position.z + DELETE_BUFFER:
		queue_free()

func _apply_materials() -> void:
	if road_material == null:
		road_material = _make_ground_material(ROAD_COLOR, ROAD_NOISE_FREQUENCY)
		verge_material = _make_ground_material(VERGE_COLOR, VERGE_NOISE_FREQUENCY)
	$MeshInstance3D.material_override = road_material
	$Verge.material_override = verge_material
	var rut := _make_mat(RUT_COLOR, 1.0)
	$StripeL.material_override = rut
	$StripeR.material_override = rut
	var edging := _make_mat(EDGING_COLOR, 0.9)
	$CurbL.material_override = edging
	$CurbR.material_override = edging

func _make_mat(color: Color, roughness: float, emission: float = 0.0) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = roughness
	if emission > 0.0:
		mat.emission_enabled = true
		mat.emission = color
		mat.emission_energy_multiplier = emission
	return mat

static func _make_ground_material(color: Color, noise_frequency: float) -> StandardMaterial3D:
	var noise := FastNoiseLite.new()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.frequency = noise_frequency
	noise.fractal_octaves = 3
	var shading := Gradient.new()
	shading.set_color(0, GROUND_SHADE)
	shading.set_color(1, Color.WHITE)
	var texture := NoiseTexture2D.new()
	texture.width = GROUND_TEXTURE_SIZE
	texture.height = GROUND_TEXTURE_SIZE
	texture.seamless = true
	texture.noise = noise
	texture.color_ramp = shading
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.albedo_texture = texture
	material.roughness = 0.95
	material.uv1_triplanar = true
	material.uv1_world_triplanar = true
	material.uv1_scale = Vector3.ONE * GROUND_TEXTURE_SCALE
	return material

func _spawn_scenery() -> void:
	for side: float in [-1.0, 1.0]:
		for lot in LOTS_PER_SIDE:
			var centre_z: float = -CHUNK_LENGTH * 0.5 + LOT_LENGTH * (lot + 0.5)
			_fill_lot(side, centre_z, _draw_lot())
		_plant_far_row(side)

static func _draw_lot() -> String:
	if lot_bag.is_empty():
		lot_bag = LOT_BAG.duplicate()
		lot_bag.shuffle()
		if lot_bag.back() == last_lot:
			lot_bag.push_front(lot_bag.pop_back())
	last_lot = lot_bag.pop_back()
	return last_lot

func _fill_lot(side: float, centre_z: float, kind: String) -> void:
	var back_edge: float = BUILDING_LINE
	if kind != GARDEN:
		back_edge = _place_building(side, centre_z, kind)
	_fence_lot(side, centre_z, kind)
	_plant_canopy_rows(side, centre_z, back_edge)
	_plant_yard(side, centre_z, kind)

func _place_building(side: float, centre_z: float, kind: String) -> float:
	var building: Node3D = BUILDING_SCENES[kind].instantiate()
	building.rotation.y = -side * PI / 2.0
	add_child(building)
	building.add_to_group(BUILDING_GROUP)
	var box := Bounds.in_parent(building)
	var front: float = BUILDING_LINE + randf_range(0.0, BUILDING_SETBACK_MAX)
	var road_face: float = box.position.x if side > 0.0 else box.end.x
	var slack: float = maxf(0.0, (LOT_LENGTH - box.size.z) * 0.5 - LOT_MARGIN)
	building.position = Vector3(
		side * front - road_face,
		VERGE_TOP_LOCAL,
		centre_z + randf_range(-slack, slack) - box.get_center().z
	)
	return front + box.size.x

func _fence_lot(side: float, centre_z: float, kind: String) -> void:
	if not FENCE_SCENES.has(kind):
		return
	var has_gate: bool = kind != GARDEN
	for piece_index in int(LOT_LENGTH / FENCE_PIECE_LENGTH):
		var offset: float = -LOT_LENGTH * 0.5 + FENCE_PIECE_LENGTH * (piece_index + 0.5)
		if has_gate and absf(offset) < GATE_HALF_WIDTH:
			continue
		var piece: Node3D = FENCE_SCENES[kind].instantiate()
		piece.rotation.y = -side * PI / 2.0
		piece.position = Vector3(side * FENCE_LINE, VERGE_TOP_LOCAL, centre_z + offset)
		add_child(piece)

func _plant_canopy_rows(side: float, centre_z: float, back_edge: float) -> void:
	var radius_limit: float = LOT_LENGTH * 0.5 - LOT_MARGIN
	for row in CANOPY_ROWS:
		var prop := _grow(CANOPY_SCENES.pick_random(), randf_range(CANOPY_SCALE_MIN, CANOPY_SCALE_MAX))
		prop.add_to_group(CANOPY_GROUP)
		var radius: float = Bounds.radius(prop)
		if radius > radius_limit:
			prop.scale *= radius_limit / radius
			radius = radius_limit
		var slack: float = radius_limit - radius
		_settle(
			prop, side,
			back_edge + radius + CANOPY_ROW_GAP + row * CANOPY_ROW_SPACING,
			centre_z + randf_range(-slack, slack)
		)

func _plant_yard(side: float, centre_z: float, kind: String) -> void:
	var has_gate: bool = FENCE_SCENES.has(kind) and kind != GARDEN
	for plant_index in YARD_PLANTS:
		var offset: float = randf_range(-LOT_LENGTH * 0.5 + YARD_INSET, LOT_LENGTH * 0.5 - YARD_INSET)
		if has_gate and absf(offset) < GATE_HALF_WIDTH:
			continue
		var prop := _grow(YARD_SCENES.pick_random(), 1.0)
		Bounds.fit_width(prop, randf_range(YARD_PLANT_WIDTH_MIN, YARD_PLANT_WIDTH_MAX))
		_settle(
			prop, side,
			randf_range(ROAD_EDGE + YARD_INSET, BUILDING_LINE - YARD_INSET),
			centre_z + offset
		)

func _plant_far_row(side: float) -> void:
	for tree_index in FAR_ROW_COUNT:
		var prop := _grow(CANOPY_SCENES.pick_random(), randf_range(FAR_ROW_SCALE_MIN, FAR_ROW_SCALE_MAX))
		_settle(
			prop, side,
			FAR_ROW_START + Bounds.radius(prop) + randf_range(0.0, FAR_ROW_DEPTH),
			randf_range(-CHUNK_LENGTH * 0.5, CHUNK_LENGTH * 0.5)
		)

func _grow(scene: PackedScene, size: float) -> Node3D:
	var prop: Node3D = scene.instantiate()
	prop.scale = Vector3.ONE * size
	prop.rotation.y = randf_range(0.0, TAU)
	add_child(prop)
	return prop

func _settle(prop: Node3D, side: float, distance: float, z: float) -> void:
	var clear_of_road: float = ROAD_EDGE + Bounds.radius(prop) + ROAD_CLEARANCE
	prop.position = Vector3(side * maxf(distance, clear_of_road), VERGE_TOP_LOCAL, z)

func _spawn_obstacle() -> void:
	# Only use scene paths that actually exist (safe during incremental dev)
	var available: Array[String] = []
	for path in OBSTACLE_PATHS:
		if ResourceLoader.exists(path):
			available.append(path)
	if available.is_empty():
		return

	var path: String = available[randi() % available.size()]
	var obstacle: Node3D = (load(path) as PackedScene).instantiate()

	var lane_x: float
	if "wide" in path:
		# Place at midpoint between two adjacent lanes (covers both, one lane stays free)
		var pair: int = randi() % 2    # 0 = left+center, 1 = center+right
		lane_x = (LANE_POSITIONS[pair] + LANE_POSITIONS[pair + 1]) / 2.0
	else:
		lane_x = LANE_POSITIONS[randi() % LANE_POSITIONS.size()]

	# Offset into the back half of the chunk so player has reaction time
	var z_local: float = randf_range(-CHUNK_LENGTH * 0.45, -CHUNK_LENGTH * 0.25)
	obstacle.position = Vector3(lane_x, FLOOR_TOP_LOCAL, z_local)
	add_child(obstacle)
