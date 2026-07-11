from protein_design.contact_weights import contact_scale_at


def test_fixed_schedule():
    assert contact_scale_at(0, 100, "fixed") == 1.0
    assert contact_scale_at(99, 100, "fixed") == 1.0


def test_heavy_schedule():
    assert contact_scale_at(50, 100, "heavy") == 4.0


def test_cosine_schedule_starts_high_ends_low():
    s0 = contact_scale_at(0, 100, "cosine")
    sN = contact_scale_at(99, 100, "cosine")
    assert abs(s0 - 2.0) < 1e-6
    assert abs(sN - 1.0) < 1e-6
