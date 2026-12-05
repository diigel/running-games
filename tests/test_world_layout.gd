extends SceneTree

const TrackChunk := preload("res://track_chunk.gd")
const CHUNK_SCENE: PackedScene = preload("res://track_chunk.tscn")
const CHUNK_COUNT: int = 40
const LAYOUT_SEED: int = 20261205

var stage: Node3D
var failed: bool = false


func _build_street() -> void:
	seed(LAYOUT_SEED)
	stage = Node3D.new()
	root.add_child(stage)
	for index in CHUNK_COUNT:
		var chunk: Node3D = CHUNK_SCENE.instantiate()
		chunk.position = Vector3(0.0, 0.0, -TrackChunk.CHUNK_LENGTH * index)
		stage.add_child(chunk)
		chunk.setup(null, true)


func _check(condition: bool, message: String) -> void:
	if condition or failed:
		return
	failed = true
	printerr("FAIL: " + message)
	print("FAIL: " + message)
	quit(1)


func _footprints(group: StringName) -> Array[Rect2]:
	var footprints: Array[Rect2] = []
	for node in get_nodes_in_group(group):
		var prop := node as Node3D
		var chunk := prop.get_parent() as Node3D
		var box := Bounds.in_parent(prop)
		footprints.append(Rect2(
			box.position.x + chunk.position.x,
			box.position.z + chunk.position.z,
			box.size.x,
			box.size.z
		))
	return footprints


func _clears_road(footprint: Rect2) -> bool:
	return footprint.position.x >= TrackChunk.ROAD_EDGE or footprint.end.x <= -TrackChunk.ROAD_EDGE


func _process(_delta: float) -> bool:
	if stage == null:
		_build_street()
		return false

	var buildings := _footprints(TrackChunk.BUILDING_GROUP)
	var canopies := _footprints(TrackChunk.CANOPY_GROUP)
	_check(buildings.size() >= CHUNK_COUNT * 2, "only %d buildings spawned" % buildings.size())
	_check(canopies.size() >= CHUNK_COUNT * 8, "only %d canopy props spawned" % canopies.size())

	for index in buildings.size():
		var building := buildings[index]
		_check(_clears_road(building), "building reaches the road: %s" % building)
		for other in range(index + 1, buildings.size()):
			_check(not building.intersects(buildings[other]),
				"buildings overlap: %s and %s" % [building, buildings[other]])
		for canopy in canopies:
			_check(not building.intersects(canopy),
				"canopy %s grows into building %s" % [canopy, building])
	for canopy in canopies:
		_check(_clears_road(canopy), "canopy overhangs the road: %s" % canopy)

	if not failed:
		print("world layout OK: %d buildings, %d canopy props, no overlap" % [buildings.size(), canopies.size()])
	return true
