pub fn add_one(x: usize) -> usize {
    x + 1
}

pub fn unchecked_index(values: &[usize], index: usize) -> usize {
    values[index]
}

macro_rules! sample_macro {
    () => {
        1usize
    };
}
