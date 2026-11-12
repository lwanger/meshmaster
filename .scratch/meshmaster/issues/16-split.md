# 16: Split

**What to build:** Split every selected model with the same plane. Each model is replaced by its two halves.

**Blocked by:** 15

**Status:** done

- [x] Each selected model is cut by the same plane (tests/test_split.py, test_models_the_plane_does_not_cut_are_left_and_the_others_are_split).
- [x] Each original model is replaced by its two halves (tests/test_split.py, test_splitting_a_box_gives_two_closed_halves_that_add_up_to_the_box).
- [x] The halves become the selection (tests/test_plane_transforms.py, test_the_split_panel_cuts_the_selected_model_with_the_chosen_plane).
