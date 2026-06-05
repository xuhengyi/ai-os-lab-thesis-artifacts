pub const SYS_WRITE: usize = 64;

pub struct UserBuffer {
    pub ptr: usize,
    pub len: usize,
}

pub fn trap_handler(syscall_id: usize, arg0: usize, arg1: usize) -> isize {
    match syscall_id {
        SYS_WRITE => sys_write(arg0, arg1),
        _ => -1,
    }
}

pub fn sys_write(ptr: usize, len: usize) -> isize {
    let buffer = UserBuffer { ptr, len };
    write_stdout(buffer)
}

pub fn write_stdout(buffer: UserBuffer) -> isize {
    if buffer.ptr == 0 {
        return -1;
    }
    buffer.len as isize
}
