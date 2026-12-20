use clap::{Parser, Subcommand};

#[derive(Debug, Parser)]
#[command(
    name = "figsmith",
    version,
    about = "FigSmith — Local-first biological schematic & multi-panel manuscript figure CLI"
)]
struct Cli {
    #[command(subcommand)]
    command: Option<Command>,
}

#[derive(Debug, Subcommand)]
enum Command {
    /// Print workspace architecture and bundled font metadata as JSON.
    Info,
}

fn main() {
    let cli = Cli::parse();
    match cli.command.unwrap_or(Command::Info) {
        Command::Info => {
            let info = figsmith_cli::cli_info();
            println!(
                "{}",
                serde_json::to_string_pretty(&info).expect("CliInfo serialization is infallible")
            );
        }
    }
}
