const Note = require('../models/note.model.js');

const escapeRegExp = (value) => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

const normalizeTags = (value) => {
  if (!value) {
    return [];
  }

  const values = Array.isArray(value) ? value : String(value).split(',');
  const uniqueTags = [];

  values.forEach((tag) => {
    const normalizedTag = String(tag).trim();
    if (normalizedTag && !uniqueTags.includes(normalizedTag)) {
      uniqueTags.push(normalizedTag);
    }
  });

  return uniqueTags;
};

const buildSearchQuery = (query) => {
  const filters = [];
  const searchValue = String(query.search || query.q || '').trim();
  const tags = normalizeTags(query.tags || query.tag);
  const tagsMode = String(query.tagsMode || query.match || 'any').toLowerCase();

  if (searchValue) {
    const searchExpression = new RegExp(escapeRegExp(searchValue), 'i');
    filters.push({
      $or: [
        { title: searchExpression },
        { content: searchExpression }
      ]
    });
  }

  if (tags.length) {
    filters.push({
      tags: tagsMode === 'all' ? { $all: tags } : { $in: tags }
    });
  }

  if (!filters.length) {
    return {};
  }

  return filters.length === 1 ? filters[0] : { $and: filters };
};

const buildNotePayload = (body, existingNote = null) => {
  const payload = {
    title: body.title || 'Untitled Note',
    content: body.content,
    tags: body.tags !== undefined
      ? normalizeTags(body.tags)
      : normalizeTags(existingNote ? existingNote.tags : [])
  };

  return payload;
};

// Create and Save a new Note
exports.create = (req, res) => {
  // Validate request
  if (!req.body.content) {
    return res.status(400).send({
      message: 'Note content can not be empty'
    });
  }

  const note = new Note(buildNotePayload(req.body));

  note.save()
    .then((data) => {
      res.send(data);
    })
    .catch((err) => {
      res.status(500).send({
        message: err.message || 'Some error occurred while creating the Note.'
      });
    });
};

// Retrieve and return all notes from the database.
exports.findAll = (req, res) => {
  const query = buildSearchQuery(req.query);

  Note.find(query)
    .sort({ updatedAt: -1, createdAt: -1 })
    .then((notes) => {
      res.send(notes);
    })
    .catch((err) => {
      res.status(500).send({
        message: err.message || 'Some error occurred while retrieving notes.'
      });
    });
};

// Find a single note with a noteId
exports.findOne = (req, res) => {
  Note.findById(req.params.noteId)
    .then((note) => {
      if (!note) {
        return res.status(404).send({
          message: 'Note not found with id ' + req.params.noteId
        });
      }

      res.send(note);
    })
    .catch((err) => {
      if (err.kind === 'ObjectId') {
        return res.status(404).send({
          message: 'Note not found with id ' + req.params.noteId
        });
      }

      return res.status(500).send({
        message: 'Error retrieving note with id ' + req.params.noteId
      });
    });
};

// Update a note identified by the noteId in the request
exports.update = (req, res) => {
  // Validate Request
  if (!req.body.content) {
    return res.status(400).send({
      message: 'Note content can not be empty'
    });
  }

  Note.findById(req.params.noteId)
    .then((note) => {
      if (!note) {
        res.status(404).send({
          message: 'Note not found with id ' + req.params.noteId
        });

        return null;
      }

      const payload = buildNotePayload(req.body, note);

      note.title = payload.title;
      note.content = payload.content;
      note.tags = payload.tags;

      return note.save();
    })
    .then((note) => {
      if (note) {
        res.send(note);
      }
    })
    .catch((err) => {
      if (err.kind === 'ObjectId') {
        return res.status(404).send({
          message: 'Note not found with id ' + req.params.noteId
        });
      }

      return res.status(500).send({
        message: 'Error updating note with id ' + req.params.noteId
      });
    });
};

// Delete a note with the specified noteId in the request
exports.delete = (req, res) => {
  Note.findByIdAndRemove(req.params.noteId)
    .then((note) => {
      if (!note) {
        return res.status(404).send({
          message: 'Note not found with id ' + req.params.noteId
        });
      }

      res.send({ message: 'Note deleted successfully!' });
    })
    .catch((err) => {
      if (err.kind === 'ObjectId' || err.name === 'NotFound') {
        return res.status(404).send({
          message: 'Note not found with id ' + req.params.noteId
        });
      }

      return res.status(500).send({
        message: 'Could not delete note with id ' + req.params.noteId
      });
    });
};
