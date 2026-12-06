extends CanvasLayer

const TOUCH_HINT: String = "Swipe ← → lane     ↑ jump     ↓ slide"
const KEYBOARD_HINT: String = "← → lane     SPACE jump     ↓ slide\nor drag the mouse like a swipe"

@onready var score_label: Label = $ScoreLabel
@onready var game_over_panel: Panel = $GameOverPanel
@onready var final_score_label: Label = $GameOverPanel/VBoxContainer/FinalScoreLabel
@onready var restart_button: Button = $GameOverPanel/VBoxContainer/RestartButton
@onready var hint_label: Label = $HintLabel


func _ready() -> void:
	game_over_panel.hide()
	restart_button.pressed.connect(_on_restart_pressed)
	hint_label.text = TOUCH_HINT if OS.has_feature("mobile") else KEYBOARD_HINT
	get_window().size_changed.connect(_fit_scale_to_window)
	_fit_scale_to_window()


func _fit_scale_to_window() -> void:
	var window := get_window()
	var pixels: Vector2 = window.size
	var base: Vector2 = window.content_scale_size
	if pixels.x <= 0.0 or pixels.y <= 0.0:
		return
	var stretch: float = minf(pixels.x / base.x, pixels.y / base.y)
	var short_side_scale: float = minf(pixels.x, pixels.y) / minf(base.x, base.y)
	window.content_scale_factor = short_side_scale / stretch


func update_score(value: int) -> void:
	score_label.text = str(value)


func show_game_over(final_score: int) -> void:
	final_score_label.text = "Score: %d" % final_score
	game_over_panel.show()
	restart_button.grab_focus()
	# Pop-in so the panel doesn't just snap into existence.
	game_over_panel.pivot_offset = game_over_panel.size / 2.0
	game_over_panel.scale = Vector2(0.8, 0.8)
	create_tween().tween_property(game_over_panel, "scale", Vector2.ONE, 0.25) \
		.set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _on_restart_pressed() -> void:
	get_tree().reload_current_scene()
