mod directive;
mod diag;
mod expr;
mod lexer;
mod pp;
mod printer;

use diag::{Diags, FileRec, Opts};
use lexer::{Lexer, Tok, K};
use pp::{Pp, Src};
use std::io::Write;
use std::rc::Rc;

fn civil(days: i64) -> (i64, u32, u32) {
    let z = days + 719468;
    let era = if z >= 0 { z } else { z - 146096 } / 146097;
    let doe = z - era * 146097;
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let y = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = (doy - (153 * mp + 2) / 5 + 1) as u32;
    let m = if mp < 10 { mp + 3 } else { mp - 9 } as u32;
    (if m <= 2 { y + 1 } else { y }, m, d)
}

fn date_time() -> (String, String) {
    let secs: i64 = match std::env::var("SOURCE_DATE_EPOCH").ok().and_then(|s| s.trim().parse::<i64>().ok()) {
        Some(v) => v,
        None => std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_secs() as i64)
            .unwrap_or(0),
    };
    let days = secs.div_euclid(86400);
    let rem = secs.rem_euclid(86400);
    let (y, m, d) = civil(days);
    const MON: [&str; 12] = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    let date = format!("{} {:>2} {}", MON[(m - 1) as usize], d, y);
    let time = format!("{:02}:{:02}:{:02}", rem / 3600, (rem % 3600) / 60, rem % 60);
    (date, time)
}

const PREDEF: &str = "\
#define __STDC__ 1
#define __STDC_HOSTED__ 1
#define __STDC_UTF_16__ 1
#define __STDC_UTF_32__ 1
#define __GNUC__ 4
#define __GNUC_MINOR__ 2
#define __GNUC_PATCHLEVEL__ 1
#define __clang__ 1
#define __clang_major__ 19
#define __clang_minor__ 1
#define __clang_patchlevel__ 7
#define __linux__ 1
#define __linux 1
#define __unix__ 1
#define __unix 1
#define __gnu_linux__ 1
#define __x86_64__ 1
#define __x86_64 1
#define __amd64__ 1
#define __amd64 1
#define __LP64__ 1
#define _LP64 1
#define __ELF__ 1
#define __CHAR_BIT__ 8
#define __SIZEOF_INT__ 4
#define __SIZEOF_LONG__ 8
#define __SIZEOF_POINTER__ 8
#define __BYTE_ORDER__ __ORDER_LITTLE_ENDIAN__
#define __ORDER_LITTLE_ENDIAN__ 1234
#define __ORDER_BIG_ENDIAN__ 4321
#define __ORDER_PDP_ENDIAN__ 3412
#define __LITTLE_ENDIAN__ 1
#define __OPTIMIZE__ 0
";

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut opts = Opts::default();
    let mut std_v: Option<String> = None;
    let mut input: Option<String> = None;
    let mut defs: Vec<(bool, String)> = Vec::new(); // (is_undef, text)
    let mut includes: Vec<String> = Vec::new();
    let mut imacros: Vec<String> = Vec::new();
    let mut incdirs: Vec<(String, bool)> = Vec::new();
    let mut dump_h = false;
    let mut keep_comments = false;
    let mut keep_dir = false;
    let mut trig = false;
    let mut i = 0;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        // helper to fetch value for options that take an argument
        let mut take = |i: &mut usize, joined: &str, opt: &str| -> String {
            if !joined.is_empty() {
                joined.to_string()
            } else if *i < args.len() {
                *i += 1;
                args[*i - 1].clone()
            } else {
                let _ = opt;
                String::new()
            }
        };
        if let Some(rest) = a.strip_prefix("-D") {
            let v = take(&mut i, rest, "-D");
            defs.push((false, v));
        } else if let Some(rest) = a.strip_prefix("-U") {
            let v = take(&mut i, rest, "-U");
            defs.push((true, v));
        } else if a == "-include" || a.starts_with("-include") && a.len() > 8 {
            let v = take(&mut i, a.strip_prefix("-include").unwrap_or(""), "-include");
            includes.push(v);
        } else if a == "-imacros" || a.starts_with("-imacros") && a.len() > 8 {
            let v = take(&mut i, a.strip_prefix("-imacros").unwrap_or(""), "-imacros");
            imacros.push(v);
        } else if a == "-isystem" || (a.starts_with("-isystem") && a.len() > 8) {
            let v = take(&mut i, a.strip_prefix("-isystem").unwrap_or(""), "-isystem");
            incdirs.push((v, true));
        } else if let Some(rest) = a.strip_prefix("-I") {
            let v = take(&mut i, rest, "-I");
            incdirs.push((v, false));
        } else if let Some(rest) = a.strip_prefix("-std=") {
            std_v = Some(rest.to_string());
        } else if a == "-ansi" {
            std_v = Some("c89".into());
            opts.std = "c89".into();
        } else if a == "-pedantic" {
            opts.pedantic = true;
        } else if a == "-pedantic-errors" {
            opts.pedantic_errors = true;
        } else if a == "-Werror" {
            opts.werror_all = true;
        } else if let Some(rest) = a.strip_prefix("-Werror=") {
            opts.werror.insert(rest.to_string());
        } else if a == "-Wall" {
            opts.wall = true;
        } else if let Some(rest) = a.strip_prefix("-Wno-") {
            opts.wno.insert(rest.to_string());
        } else if let Some(rest) = a.strip_prefix("-W") {
            opts.wexplicit.insert(rest.to_string());
        } else if a == "-H" {
            dump_h = true;
        } else if a == "-C" {
            keep_comments = true;
        } else if a == "-CC" {
            keep_comments = true;
            keep_dir = true;
        } else if a == "-trigraphs" {
            trig = true;
        } else if a.starts_with('-') && a.len() > 1 {
            // ignored options (-f..., -x etc.)
        } else if input.is_none() {
            input = Some(a);
        }
    }
    let _ = keep_comments;
    let std_name = std_v.clone().unwrap_or_default();
    opts.std = std_name.clone();
    let mut pp = Pp::new(opts);
    let stdc_version: Option<&str> = match std_name.as_str() {
        "c89" | "c90" | "iso9899:1990" | "gnu89" => None,
        "c99" | "c9x" | "iso9899:1999" | "iso9899:199x" | "gnu99" | "gnu9x" => Some("199901L"),
        "c11" | "c1x" | "iso9899:2011" | "gnu11" | "gnu1x" => Some("201112L"),
        _ => Some("201710L"),
    };
    pp.std_version = stdc_version;
    pp.strict_ansi = !std_name.is_empty() && !std_name.starts_with("gnu");
    pp.trig = trig;
    pp.dump_h = dump_h;
    pp.keep_comments = keep_comments;
    pp.keep_dir_comments = keep_dir;
    pp.incdirs = incdirs;
    let (d, t) = date_time();
    pp.date_time = (d.clone(), t.clone());

    // predefined macros
    let mut predef = String::from(PREDEF);
    if let Some(v) = stdc_version {
        predef.push_str(&format!("#define __STDC_VERSION__ {}\n", v));
    }
    if pp.strict_ansi {
        predef.push_str("#define __STRICT_ANSI__ 1\n");
    }
    for b in [
        ("__FILE__", "__FILE__"),
    ] {
        let _ = b;
    }
    let builtins = [
        ("__FILE__", pp::Builtin::File),
        ("__BASE_FILE__", pp::Builtin::BaseFile),
        ("__FILE_NAME__", pp::Builtin::FileName),
        ("__LINE__", pp::Builtin::Line),
        ("__COUNTER__", pp::Builtin::Counter),
        ("__INCLUDE_LEVEL__", pp::Builtin::IncLevel),
        ("__DATE__", pp::Builtin::Date),
        ("__TIME__", pp::Builtin::Time),
        ("__has_include", pp::Builtin::HasInclude),
        ("__has_include_next", pp::Builtin::HasIncludeNext),
    ];
    for (n, b) in builtins {
        pp.macros.insert(Rc::from(n), Rc::new(pp::Macro { func: false, params: vec![], variadic: false, body: vec![], builtin: Some(b) }));
    }
    // file records: 0 built-in, 1 command-line, 2 main
    pp.d.files.push(FileRec { name: Rc::from("<command-line>"), text: Rc::new(Vec::new()), linemap: vec![] });
    let mut cl = String::new();
    for (un, v) in &defs {
        if *un {
            cl.push_str(&format!("#undef {}\n", v));
        } else if let Some((n, val)) = v.split_once('=') {
            cl.push_str(&format!("#define {} {}\n", n, val));
        } else {
            cl.push_str(&format!("#define {} 1\n", v));
        }
    }
    // run builtin definitions
    let mut pre_run = |pp: &mut Pp, text: &[u8], file: u32| {
        let lex = Lexer::new(text, file, false, &mut pp.d);
        pp.srcs.push(Src { lex, dir: String::new(), conds: vec![], dir_idx: None });
        loop {
            let t = pp.get_tok();
            if t.k == K::Eof {
                break;
            }
        }
        pp.srcs.clear();
    };
    pre_run(&mut pp, predef.as_bytes(), 0);
    pre_run(&mut pp, cl.as_bytes(), 1);
    let input = match input {
        Some(s) => s,
        None => {
            eprintln!("error: no input file");
            std::process::exit(1);
        }
    };
    let bytes = match std::fs::read(&input) {
        Ok(b) => b,
        Err(_) => {
            pp.d.out.extend_from_slice(format!("fatal error: '{}' file not found\n1 error generated.\n", input).as_bytes());
            pp.d.flush();
            std::process::exit(1);
        }
    };
    pp.main_name = input.clone();
    pp.d.files.push(FileRec { name: Rc::from(input.as_str()), text: Rc::new(bytes.clone()), linemap: vec![] });
    let mainid = pp.d.files.len() as u32 - 1;
    // -imacros: process as directives only
    pp.quiet = true;
    for f in imacros.clone() {
        let fake = Tok::mk(K::Punct, "#");
        pp.push_include_pub(&fake, &f);
        let depth = pp.srcs.len();
        while pp.srcs.len() >= depth {
            let t = pp.get_tok();
            if t.k == K::Eof {
                break;
            }
        }
    }
    pp.quiet = false;
    let dir = match input.rfind('/') {
        Some(p) => input[..p].to_string(),
        None => String::new(),
    };
    let lex = Lexer::new(&bytes, mainid, pp.trig, &mut pp.d);
    pp.srcs.push(Src { lex, dir, conds: vec![], dir_idx: None });
    pp.fmeta.push(pp::FileMeta { depth: 1, system: false, path: input.clone() });
    pp.out.extend_from_slice(format!("# 0 \"{}\"\n# 0 \"<built-in>\"\n# 0 \"<command-line>\"\n# 1 \"{}\"\n", input, input).as_bytes());
    pp.cur_name = Rc::from(input.as_str());
    pp.cur_line = 1;
    pp.at_bol = true;
    pp.cur_file = Some(mainid);
    for f in includes.iter().rev() {
        let fake = Tok::mk(K::Punct, "#");
        pp.push_include_pub(&fake, f);
    }
    if !pp.d.fatal {
        pp.run_print();
    }
    let main_conds = std::mem::take(&mut pp.srcs.last_mut().map(|s| std::mem::take(&mut s.conds)).unwrap_or_default());
    pp.check_conds(main_conds);
    let code = if pp.d.nerrors > 0 || pp.d.fatal { 1 } else { 0 };
    let mut so = std::io::stdout().lock();
    let _ = so.write_all(&pp.out);
    let _ = so.flush();
    pp.d.flush();
    std::process::exit(code);
}
